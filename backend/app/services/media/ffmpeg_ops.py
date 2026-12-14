import json
import math
import re
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from app.config import settings
from app.services.nlp.formatter import PLATFORM_SPECS
from app.utils.storage import run_subprocess, seconds_to_srt_time

MIN_SPEED = 0.25
MAX_SPEED = 4.0

SPEED_PRESETS: List[Dict[str, Any]] = [
    {"speed": 0.25, "label": "0.25x", "mode": "Ultra Slow Motion"},
    {"speed": 0.5, "label": "0.5x", "mode": "Slow Motion"},
    {"speed": 0.75, "label": "0.75x", "mode": "Slight Slow Motion"},
    {"speed": 1.0, "label": "1x", "mode": "Normal"},
    {"speed": 1.25, "label": "1.25x", "mode": "Slight Fast"},
    {"speed": 1.5, "label": "1.5x", "mode": "Fast"},
    {"speed": 2.0, "label": "2x", "mode": "Double Speed"},
    {"speed": 3.0, "label": "3x", "mode": "Triple Speed"},
    {"speed": 4.0, "label": "4x", "mode": "Maximum Fast"},
]
_PRESET_MAP = {p["speed"]: p["mode"] for p in SPEED_PRESETS}


def validate_speed(speed: Any) -> float:
    if isinstance(speed, bool) or speed is None:
        raise ValueError("Speed must be numeric between 0.25 and 4.0.")
    try:
        val = float(speed)
    except (TypeError, ValueError):
        raise ValueError(f"Invalid speed '{speed}'.")
    if not math.isfinite(val) or val < MIN_SPEED or val > MAX_SPEED:
        raise ValueError(f"Speed {val}x must be between {MIN_SPEED}x and {MAX_SPEED}x.")
    return round(val, 2)


def get_speed_mode_label(speed: float) -> str:
    rounded = round(float(speed), 2)
    if rounded in _PRESET_MAP:
        return _PRESET_MAP[rounded]
    return f"Custom Slow ({rounded}x)" if rounded < 1.0 else f"Custom Fast ({rounded}x)"


def _parse_fps(raw_rate: str) -> float:
    if not raw_rate or raw_rate == "0/0":
        return 30.0
    if "/" in raw_rate:
        num, den = raw_rate.split("/", 1)
        try:
            n, d = float(num), float(den)
            return round(n / d, 3) if d > 0 else 30.0
        except ValueError:
            return 30.0
    try:
        return float(raw_rate)
    except ValueError:
        return 30.0


def probe_media(file_path: Path) -> Dict[str, Any]:
    """Inspect media streams, dimensions, sample rate, and A/V durations via ffprobe."""
    empty = {
        "duration": 0.0, "video_duration": 0.0, "audio_duration": 0.0,
        "width": 0, "height": 0, "fps": 0.0, "sample_rate": 44100,
        "has_video": False, "has_audio": False, "format_name": "",
    }
    cmd = [settings.FFPROBE_BIN, "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", str(file_path)]
    code, out, _ = run_subprocess(cmd, timeout=30)
    if code != 0 or not out:
        return empty
    try:
        data = json.loads(out)
        streams = data.get("streams", [])
        fmt = data.get("format", {})
        duration = float(fmt.get("duration") or 0.0)
        v_s = next((s for s in streams if s.get("codec_type") == "video"), None)
        a_s = next((s for s in streams if s.get("codec_type") == "audio"), None)
        v_dur = float(v_s.get("duration") or duration or 0.0) if v_s else 0.0
        a_dur = float(a_s.get("duration") or duration or 0.0) if a_s else 0.0
        if duration == 0.0:
            duration = v_dur or a_dur
        return {
            "duration": round(duration, 4),
            "video_duration": round(v_dur, 4),
            "audio_duration": round(a_dur, 4),
            "width": int(v_s.get("width", 0)) if v_s else 0,
            "height": int(v_s.get("height", 0)) if v_s else 0,
            "fps": _parse_fps(v_s.get("avg_frame_rate") or v_s.get("r_frame_rate", "")) if v_s else 0.0,
            "sample_rate": int(a_s.get("sample_rate") or 44100) if a_s else 44100,
            "has_video": v_s is not None,
            "has_audio": a_s is not None,
            "format_name": fmt.get("format_name", ""),
        }
    except Exception:
        return empty


def extract_audio(input_file: Path, output_wav: Path) -> bool:
    """Extract 16kHz mono PCM wav for Whisper speech recognition."""
    if not probe_media(input_file).get("has_audio", False):
        return False
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        settings.FFMPEG_BIN, "-y",
        "-threads", str(settings.FFMPEG_THREADS),
        "-i", str(input_file),
        "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
        str(output_wav),
    ]
    code, _, _ = run_subprocess(cmd, timeout=300)
    return code == 0 and output_wav.exists()


def detect_scenes(video_path: Path) -> List[float]:
    """Detect visual scene transitions via FFmpeg scene filter."""
    if not probe_media(video_path).get("has_video", True):
        return []
    cmd = [
        settings.FFMPEG_BIN,
        "-threads", str(settings.FFMPEG_THREADS),
        "-i", str(video_path),
        "-vf", "fps=2,scale=320:-2,select='gt(scene,0.35)',showinfo",
        "-f", "null", "-",
    ]
    _, _, stderr = run_subprocess(cmd, timeout=120)
    deduped: List[float] = []
    for ts in sorted(float(m) for m in re.findall(r"pts_time:([0-9\.]+)", stderr)):
        if not deduped or (ts - deduped[-1]) >= 1.0:
            deduped.append(round(ts, 2))
    return deduped


def build_atempo_filters(speed: float, preserve_pitch: bool = True, sample_rate: int = 44100) -> str:
    if abs(speed - 1.0) < 1e-4:
        return ""
    if not preserve_pitch:
        sr = max(8000, int(sample_rate or 44100))
        return f"asetrate={max(4000, int(round(sr * speed)))},aresample={sr}"
    factors: List[float] = []
    rem = float(speed)
    while rem > 2.0 + 1e-6:
        factors.append(2.0)
        rem /= 2.0
    while rem < 0.5 - 1e-6:
        factors.append(0.5)
        rem /= 0.5
    factors.append(round(rem, 4))
    return ",".join(f"atempo={f:g}" for f in factors)


def build_video_setpts_filter(speed: float, reset_start_pts: bool = True) -> str:
    if abs(speed - 1.0) < 1e-4:
        return "setpts=PTS-STARTPTS" if reset_start_pts else ""
    return f"setpts=(PTS-STARTPTS)/{speed:g}" if reset_start_pts else f"setpts=PTS/{speed:g}"


def calculate_speed_preview(
    original_duration: float,
    speed: float,
    platform_id: Optional[str] = None,
    preserve_pitch: bool = True,
) -> Dict[str, Any]:
    spd = validate_speed(speed)
    orig = max(0.0, round(float(original_duration), 3))
    expected = round(orig / spd, 3) if orig > 0 else 0.0
    trimmed = False
    final_dur = expected
    max_sec = None
    if platform_id and platform_id in PLATFORM_SPECS:
        max_sec = float(PLATFORM_SPECS[platform_id]["max_seconds"])
        if expected > max_sec:
            trimmed = True
            final_dur = max_sec
    return {
        "speed": spd,
        "mode": get_speed_mode_label(spd),
        "original_duration": orig,
        "adjusted_duration": expected,
        "final_platform_duration": round(final_dur, 3),
        "platform_max_seconds": max_sec,
        "trimmed_for_platform": trimmed,
        "preserve_pitch": preserve_pitch,
        "setpts_filter": build_video_setpts_filter(spd),
        "atempo_filter": build_atempo_filters(spd, preserve_pitch=preserve_pitch),
    }


def _build_reframe_filter(
    target_w: int,
    target_h: int,
    source_w: int,
    source_h: int,
    reframe_mode: str,
    speed: float,
) -> Tuple[str, bool]:
    speed_expr = build_video_setpts_filter(speed, reset_start_pts=True)
    if abs((max(1, source_w) / max(1, source_h)) - (target_w / max(1, target_h))) < 0.05:
        return f"{speed_expr},scale={target_w}:{target_h}", False
    if reframe_mode == "crop":
        return f"{speed_expr},scale={target_w}:{target_h}:force_original_aspect_ratio=increase,crop={target_w}:{target_h}", False

    bw = max(160, (target_w // 4) - ((target_w // 4) % 2))
    bh = max(160, (target_h // 4) - ((target_h // 4) % 2))
    complex_fg = (
        f"[0:v]{speed_expr},split=2[bg_in][fg_in];"
        f"[bg_in]scale={bw}:{bh}:force_original_aspect_ratio=increase,crop={bw}:{bh},boxblur=6:2,scale={target_w}:{target_h}:flags=bilinear[bg];"
        f"[fg_in]scale={target_w}:-2:force_original_aspect_ratio=decrease[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2[outv]"
    )
    return complex_fg, True


def apply_speed_to_media(
    input_path: Path,
    output_path: Path,
    speed: float,
    preserve_pitch: bool = True,
    start: Optional[float] = None,
    end: Optional[float] = None,
    platform_id: Optional[str] = None,
    reframe_mode: str = "blur",
) -> Dict[str, Any]:
    """Apply 0.25x-4x speed + optional platform reframing via FFmpeg and verify via ffprobe."""
    spd = validate_speed(speed)
    if not input_path.exists():
        return {"success": False, "error": f"Source media file not found: {input_path.name}", "speed": spd, "speed_processed": False}

    src_meta = probe_media(input_path)
    has_video = bool(src_meta.get("has_video", False))
    has_audio = bool(src_meta.get("has_audio", False))
    if not has_video and not has_audio:
        return {"success": False, "error": "Source file has neither video nor audio streams.", "speed": spd, "speed_processed": False}

    src_dur = float(src_meta.get("duration") or 0.0)
    clip_start = max(0.0, float(start)) if start is not None else 0.0
    clip_end = float(end) if end is not None else src_dur
    if clip_end <= clip_start:
        clip_end = src_dur if src_dur > clip_start else clip_start + 1.0

    orig_dur = round(clip_end - clip_start, 3)
    is_trimmed = False
    read_dur = orig_dur
    if platform_id and platform_id in PLATFORM_SPECS:
        max_sec = float(PLATFORM_SPECS[platform_id]["max_seconds"])
        if (orig_dur / spd) > max_sec:
            is_trimmed = True
            read_dur = round(max_sec * spd, 3)

    expected_dur = round(read_dur / spd, 3)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    is_full = start is None and end is None
    is_normal = abs(spd - 1.0) < 1e-4

    if is_normal and is_full and platform_id is None and input_path.suffix.lower() == output_path.suffix.lower():
        if input_path.resolve() != output_path.resolve():
            shutil.copy2(input_path, output_path)
        p_out = probe_media(output_path)
        return {
            "success": True, "speed": 1.0, "mode": get_speed_mode_label(1.0),
            "original_duration": orig_dur, "expected_duration": expected_dur,
            "adjusted_duration": round(float(p_out.get("duration") or orig_dur), 3),
            "av_sync_diff": round(abs(p_out.get("video_duration", 0.0) - p_out.get("audio_duration", 0.0)), 3) if (has_video and has_audio) else 0.0,
            "preserve_pitch": preserve_pitch, "speed_processed": False, "trimmed": False,
            "width": p_out.get("width", src_meta.get("width", 0)),
            "height": p_out.get("height", src_meta.get("height", 0)),
            "error": None,
        }

    cmd: List[str] = [settings.FFMPEG_BIN, "-y", "-threads", str(settings.FFMPEG_THREADS)]
    if not is_full or is_trimmed:
        cmd.extend(["-ss", f"{clip_start:.3f}", "-t", f"{read_dur:.3f}"])
    cmd.extend(["-i", str(input_path)])

    atempo_chain = build_atempo_filters(spd, preserve_pitch=preserve_pitch, sample_rate=int(src_meta.get("sample_rate") or 44100))
    audio_filter = f"asetpts=PTS-STARTPTS,{atempo_chain}" if atempo_chain else "asetpts=PTS-STARTPTS"

    if not has_video and has_audio:
        if atempo_chain:
            cmd.extend(["-af", audio_filter])
        ext = output_path.suffix.lower()
        if ext == ".mp3":
            cmd.extend(["-vn", "-c:a", "libmp3lame", "-b:a", "192k", str(output_path)])
        elif ext == ".wav":
            cmd.extend(["-vn", "-c:a", "pcm_s16le", str(output_path)])
        else:
            cmd.extend(["-vn", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(output_path)])
    else:
        if platform_id and platform_id in PLATFORM_SPECS:
            spec = PLATFORM_SPECS[platform_id]
            v_filter, is_complex = _build_reframe_filter(
                spec["width"], spec["height"], int(src_meta.get("width") or 1920), int(src_meta.get("height") or 1080), reframe_mode, spd
            )
        else:
            v_filter = build_video_setpts_filter(spd, reset_start_pts=True)
            is_complex = False

        if is_complex:
            if has_audio:
                cmd.extend(["-filter_complex", f"{v_filter};[0:a]{audio_filter}[outa]", "-map", "[outv]", "-map", "[outa]"])
            else:
                cmd.extend(["-filter_complex", v_filter, "-map", "[outv]"])
        else:
            if v_filter:
                cmd.extend(["-vf", v_filter])
            cmd.extend(["-map", "0:v:0"])
            if has_audio:
                cmd.extend(["-map", "0:a:0"])
                if atempo_chain:
                    cmd.extend(["-af", audio_filter])

        preset = "ultrafast" if settings.FFMPEG_THREADS <= 2 else "veryfast"
        cmd.extend(["-c:v", "libx264", "-preset", preset, "-crf", "22", "-pix_fmt", "yuv420p"])
        if has_audio:
            cmd.extend(["-c:a", "aac", "-b:a", "160k"])
        cmd.extend(["-movflags", "+faststart", str(output_path)])

    code, _, stderr = run_subprocess(cmd, timeout=600)
    if code != 0 or not output_path.exists():
        return {"success": False, "error": f"FFmpeg failed: {stderr[:300]}", "speed": spd, "speed_processed": False}

    p_out = probe_media(output_path)
    actual_dur = round(float(p_out.get("duration") or expected_dur), 3)
    v_d, a_d = float(p_out.get("video_duration") or 0.0), float(p_out.get("audio_duration") or 0.0)
    return {
        "success": True, "speed": spd, "mode": get_speed_mode_label(spd),
        "original_duration": orig_dur, "expected_duration": expected_dur, "adjusted_duration": actual_dur,
        "av_sync_diff": round(abs(v_d - a_d), 3) if (has_video and has_audio and v_d > 0 and a_d > 0) else 0.0,
        "preserve_pitch": preserve_pitch, "speed_processed": not is_normal, "trimmed": is_trimmed,
        "width": p_out.get("width", src_meta.get("width", 0)),
        "height": p_out.get("height", src_meta.get("height", 0)),
        "error": None,
    }


def render_thumbnail(source_media: Path, timestamp: float, output_thumb_path: Path) -> bool:
    output_thumb_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [settings.FFMPEG_BIN, "-y", "-ss", f"{timestamp:.2f}", "-i", str(source_media), "-vframes", "1", "-q:v", "2", str(output_thumb_path)]
    code, _, _ = run_subprocess(cmd, timeout=30)
    return code == 0 and output_thumb_path.exists()


def render_audio_clip_and_audiogram(
    input_audio: Path,
    start: float,
    end: float,
    platform_id: str,
    output_mp3_path: Path,
    output_video_path: Path,
    speed: float = 1.0,
    preserve_pitch: bool = True,
) -> Tuple[bool, Optional[str]]:
    spd = validate_speed(speed)
    output_mp3_path.parent.mkdir(parents=True, exist_ok=True)
    output_video_path.parent.mkdir(parents=True, exist_ok=True)
    spec = PLATFORM_SPECS.get(platform_id, PLATFORM_SPECS["instagram"])
    orig_dur = max(0.5, float(end) - float(start))
    max_sec = float(spec["max_seconds"])
    read_dur = min(orig_dur, max_sec * spd) if (orig_dur / spd) > max_sec else orig_dur
    out_dur = read_dur / spd

    src_meta = probe_media(input_audio)
    atempo_chain = build_atempo_filters(spd, preserve_pitch=preserve_pitch, sample_rate=int(src_meta.get("sample_rate") or 44100))
    audio_filter = f"asetpts=PTS-STARTPTS,{atempo_chain}" if atempo_chain else "asetpts=PTS-STARTPTS"

    run_subprocess(
        [settings.FFMPEG_BIN, "-y", "-threads", str(settings.FFMPEG_THREADS), "-ss", f"{start:.3f}", "-t", f"{read_dur:.3f}", "-i", str(input_audio), "-af", audio_filter, "-c:a", "libmp3lame", "-b:a", "192k", str(output_mp3_path)],
        timeout=90,
    )
    wave_filter = (
        f"color=c=0x2A1810:s={spec['width']}x{spec['height']}:d={out_dur:.3f}[bg];"
        f"[0:a]{audio_filter},asplit=2[aud_wave][aud_out];"
        f"[aud_wave]showwaves=s={spec['width']}x300:mode=line:colors=0xC98B5B[wave];"
        f"[bg][wave]overlay=0:(H-h)/2[outv]"
    )
    code, _, stderr = run_subprocess(
        [
            settings.FFMPEG_BIN, "-y", "-threads", str(settings.FFMPEG_THREADS),
            "-ss", f"{start:.3f}", "-t", f"{read_dur:.3f}", "-i", str(input_audio),
            "-filter_complex", wave_filter, "-map", "[outv]", "-map", "[aud_out]",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "22", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(output_video_path),
        ],
        timeout=180,
    )
    if code != 0 or not output_video_path.exists():
        return False, f"Audiogram render error: {stderr[:200]}"
    return True, None


def generate_clip_srt(
    clip_start: float,
    clip_end: float,
    segments: List[Dict[str, Any]],
    output_srt_path: Path,
    speed: float = 1.0,
) -> str:
    spd = validate_speed(speed)
    lines: List[str] = []
    idx = 1
    clip_dur = clip_end - clip_start
    for seg in segments:
        s_start, s_end = float(seg["start"]), float(seg["end"])
        if s_end > clip_start and s_start < clip_end:
            ls = max(0.0, s_start - clip_start) / spd
            le = min(clip_dur, s_end - clip_start) / spd
            if le > ls:
                lines.extend([str(idx), f"{seconds_to_srt_time(ls)} --> {seconds_to_srt_time(le)}", seg["text"], ""])
                idx += 1
    srt_text = "\n".join(lines)
    output_srt_path.parent.mkdir(parents=True, exist_ok=True)
    output_srt_path.write_text(srt_text, encoding="utf-8")
    return srt_text
