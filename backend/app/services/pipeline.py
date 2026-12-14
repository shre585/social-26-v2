import asyncio
import datetime
import traceback
from pathlib import Path
from typing import Any, Dict, List, Optional
from app.config import settings
from app.repositories.job_repo import load_job, save_job
from app.services.ai_providers import get_ai_provider
from app.services.media.document_ops import extract_docx_text, extract_pdf_text, extract_raw_text, text_to_segments
from app.services.media.ffmpeg_ops import (
    apply_speed_to_media,
    detect_scenes,
    extract_audio,
    generate_clip_srt,
    probe_media,
    render_audio_clip_and_audiogram,
    render_thumbnail,
    validate_speed,
)
from app.services.media.transcription import transcribe_audio_detailed
from app.services.nlp.analyzer import analyze_transcript
from app.services.nlp.extras import build_carousel_slides, generate_extras
from app.services.nlp.formatter import PLATFORM_SPECS, compose_post
from app.services.nlp.ranker import validate_and_rank
from app.utils.storage import get_output_dir

job_semaphore = asyncio.Semaphore(settings.MAX_CONCURRENT_JOBS)


def update_job_progress(job_id: str, stage: str, progress: int, message: str, **kwargs) -> None:
    job = load_job(job_id)
    if not job:
        return
    job["stage"] = stage
    job["progress"] = progress
    job["message"] = message
    job["updated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    for k, v in kwargs.items():
        job[k] = v
    save_job(job_id, job)


async def build_and_render_clips(
    job_id: str,
    kind: str,
    file_path: Path,
    job_out_dir: Path,
    segments: List[Dict[str, Any]],
    raw_topics: List[Dict[str, Any]],
    total_duration: float,
    scenes: List[float],
    platforms: List[str],
    tone: str,
    min_clip_seconds: int,
    max_clip_seconds: int,
    max_clips: int,
    reframe: str,
    default_speed: float = 1.0,
    platform_speeds: Optional[Dict[str, float]] = None,
    preserve_pitch: bool = True,
) -> tuple[List[Dict[str, Any]], List[str]]:
    platform_speeds = platform_speeds or {}
    errors: List[str] = []
    validated = validate_and_rank(raw_topics, segments, total_duration, scenes, min_clip_seconds, max_clip_seconds, max_clips)
    final_clips: List[Dict[str, Any]] = []

    for c in validated:
        cid = c["id"]
        clip_dir = job_out_dir / cid
        clip_dir.mkdir(parents=True, exist_ok=True)
        clip_speed = validate_speed(default_speed)
        srt_path = clip_dir / "captions.srt"
        generate_clip_srt(c["start"], c["end"], segments, srt_path, speed=clip_speed)

        thumb_url = None
        if kind == "video":
            thumb_path = clip_dir / "thumbnail.jpg"
            t_ts = min(total_duration, c["start"] + 1.5) if total_duration > 0 else c["start"]
            if await asyncio.to_thread(render_thumbnail, file_path, t_ts, thumb_path):
                thumb_url = f"/files/{job_id}/{cid}/thumbnail.jpg"

        slides = build_carousel_slides(c["title"], c["hook"], c["key_points"], c["keywords"])
        platforms_map: Dict[str, Any] = {}

        for pid in platforms:
            spec = PLATFORM_SPECS.get(pid, PLATFORM_SPECS["instagram"])
            p_speed = validate_speed(platform_speeds.get(pid, clip_speed))
            content_dict = compose_post(pid, c["title"], c["caption"], c.get("hashtags", []), tone=tone, key_points=c.get("key_points"))
            media_info = None

            if kind == "video":
                out_name = f"clip_{pid}.mp4"
                out_path = clip_dir / out_name
                res = await asyncio.to_thread(
                    apply_speed_to_media,
                    input_path=file_path, output_path=out_path, speed=p_speed, preserve_pitch=preserve_pitch,
                    start=c["start"], end=c["end"], platform_id=pid, reframe_mode=reframe,
                )
                if res.get("success"):
                    media_info = {
                        "url": f"/files/{job_id}/{cid}/{out_name}", "download": f"/api/download/{job_id}/{cid}/{out_name}",
                        "type": "video/mp4", "width": res.get("width") or spec["width"], "height": res.get("height") or spec["height"],
                        "duration": res.get("adjusted_duration", c["duration"] / p_speed), "speed": p_speed,
                        "original_duration": c["duration"], "adjusted_duration": res.get("adjusted_duration", c["duration"] / p_speed),
                        "preserve_pitch": preserve_pitch, "speed_processed": abs(p_speed - 1.0) >= 1e-4,
                        "av_sync_diff": res.get("av_sync_diff", 0.0), "trimmed": bool(res.get("trimmed", False)), "error": None,
                    }
                else:
                    err = res.get("error") or "FFmpeg render failed"
                    errors.append(f"{cid}/{pid}: {err}")
                    media_info = {
                        "url": "", "download": "", "type": "video/mp4", "width": spec["width"], "height": spec["height"],
                        "duration": c["duration"], "speed": p_speed, "original_duration": c["duration"],
                        "adjusted_duration": round(c["duration"] / p_speed, 3), "preserve_pitch": preserve_pitch,
                        "speed_processed": False, "av_sync_diff": 0.0, "trimmed": False, "error": err,
                    }
            elif kind == "audio":
                out_name = f"audiogram_{pid}.mp4"
                out_path = clip_dir / out_name
                mp3_path = clip_dir / "clip.mp3"
                ok, err = await asyncio.to_thread(
                    render_audio_clip_and_audiogram,
                    input_audio=file_path, start=c["start"], end=c["end"], platform_id=pid,
                    output_mp3_path=mp3_path, output_video_path=out_path, speed=p_speed, preserve_pitch=preserve_pitch,
                )
                if ok:
                    meta = await asyncio.to_thread(probe_media, out_path)
                    adj = round(float(meta.get("duration") or (c["duration"] / p_speed)), 3)
                    media_info = {
                        "url": f"/files/{job_id}/{cid}/{out_name}", "download": f"/api/download/{job_id}/{cid}/{out_name}",
                        "type": "video/mp4", "width": spec["width"], "height": spec["height"], "duration": adj, "speed": p_speed,
                        "original_duration": c["duration"], "adjusted_duration": adj, "preserve_pitch": preserve_pitch,
                        "speed_processed": abs(p_speed - 1.0) >= 1e-4,
                        "av_sync_diff": round(abs(meta.get("video_duration", 0.0) - meta.get("audio_duration", 0.0)), 3),
                        "trimmed": False, "error": None,
                    }
                else:
                    errors.append(f"{cid}/{pid}: {err}")
                    media_info = {
                        "url": "", "download": "", "type": "video/mp4", "width": spec["width"], "height": spec["height"],
                        "duration": c["duration"], "speed": p_speed, "original_duration": c["duration"],
                        "adjusted_duration": round(c["duration"] / p_speed, 3), "preserve_pitch": preserve_pitch,
                        "speed_processed": False, "av_sync_diff": 0.0, "trimmed": False, "error": err,
                    }

            platforms_map[pid] = {
                "label": spec["label"], "emoji": spec["emoji"], "aspect": spec["aspect"],
                "best_time": spec["best_times"][0] if spec["best_times"] else "Daily",
                "tip": spec["tip"], "content": content_dict, "media": media_info,
            }

        final_clips.append({
            **c,
            "adjusted_duration": round(c["original_duration"] / clip_speed, 3),
            "speed": clip_speed,
            "preserve_pitch": preserve_pitch,
            "speed_processed": abs(clip_speed - 1.0) >= 1e-4,
            "carousel": slides,
            "thumbnail": thumb_url,
            "srt": f"/files/{job_id}/{cid}/captions.srt",
            "audio": f"/files/{job_id}/{cid}/clip.mp3" if kind == "audio" else None,
            "platforms": platforms_map,
        })
    return final_clips, errors


async def run_pipeline(
    job_id: str,
    platforms: List[str],
    purpose: str = "general",
    tone: str = "educational",
    language: str = "english",
    max_clips: int = 5,
    min_clip_seconds: int = 15,
    max_clip_seconds: int = 60,
    reframe: str = "blur",
    default_speed: float = 1.0,
    platform_speeds: Optional[Dict[str, float]] = None,
    preserve_pitch: bool = True,
) -> None:
    async with job_semaphore:
        try:
            job = load_job(job_id)
            if not job:
                return
            cfg = {
                "platforms": platforms, "purpose": purpose, "tone": tone, "language": language,
                "max_clips": max_clips, "min_clip_seconds": min_clip_seconds, "max_clip_seconds": max_clip_seconds,
                "reframe": reframe, "default_speed": default_speed, "platform_speeds": platform_speeds or {}, "preserve_pitch": preserve_pitch,
            }
            update_job_progress(job_id, "initializing", 5, "Initializing pipeline...", status="processing", error=None, pipeline_config=cfg)

            kind = job.get("kind", "video")
            file_path = Path(job.get("filepath", ""))
            out_dir = get_output_dir(job_id)
            segments: List[Dict[str, Any]] = []
            detected_lang = language
            total_duration = 0.0
            scenes: List[float] = []
            video_meta: Dict[str, Any] = {}
            speech_detected = True
            stt_warning: Optional[str] = None

            if kind in {"video", "audio"}:
                update_job_progress(job_id, "extract", 15, "Inspecting media and extracting clean audio...")
                video_meta = await asyncio.to_thread(probe_media, file_path)
                total_duration = float(video_meta.get("duration", 0.0))
                wav_path = out_dir / "audio_extracted.wav"
                if not video_meta.get("has_audio", False):
                    speech_detected = False
                    stt_warning = "Media contains no audio track. Speech-based topic cutting was skipped."
                else:
                    if not await asyncio.to_thread(extract_audio, file_path, wav_path):
                        wav_path = file_path
                    update_job_progress(job_id, "transcribe", 30, "Transcribing speech with timestamps...")
                    segments, detected_lang, stt_info = await asyncio.to_thread(transcribe_audio_detailed, wav_path)
                    speech_detected = bool(stt_info.get("speech_detected", False))
                    if not speech_detected:
                        stt_warning = stt_info.get("reason") or "No speech detected in media."
            elif kind == "document":
                update_job_progress(job_id, "extract", 20, "Extracting document text...")
                doc_text = await asyncio.to_thread(extract_pdf_text if file_path.suffix.lower() == ".pdf" else extract_docx_text, file_path)
                update_job_progress(job_id, "transcribe", 35, "Parsing document sections...")
                segments = text_to_segments(doc_text)
                total_duration = segments[-1]["end"] if segments else 60.0
            elif kind == "text":
                update_job_progress(job_id, "extract", 20, "Reading plaintext content...")
                raw_text = await asyncio.to_thread(extract_raw_text, file_path)
                update_job_progress(job_id, "transcribe", 35, "Parsing text sections...")
                segments = text_to_segments(raw_text)
                total_duration = segments[-1]["end"] if segments else 60.0

            provider_obj = get_ai_provider()
            ai_provider = provider_obj.name if provider_obj else "mock"
            ai_model = None
            if provider_obj:
                try:
                    ai_model = (await provider_obj.check_model_availability(timeout=8.0)).get("selected_model")
                except Exception:
                    ai_model = provider_obj.get_selected_model()

            raw_topics: List[Dict[str, Any]] = []
            keywords: List[str] = []
            warning: Optional[str] = stt_warning
            if segments:
                update_job_progress(job_id, "analyze", 45, f"Analyzing context & topics ({purpose.upper()} mode)...")
                analysis, ana_warn = await analyze_transcript(
                    segments, purpose, tone, language, min_clip_seconds, max_clip_seconds, max_clips,
                    source_filename=str(job.get("filename") or ""),
                )
                raw_topics = analysis.get("topics", [])
                summary = analysis.get("summary", "Automated content breakdown.")
                keywords = analysis.get("keywords", [])
                if ana_warn:
                    warning = f"{warning} {ana_warn}".strip() if warning else ana_warn
            else:
                summary = stt_warning or "No spoken content detected."

            used_fb = bool(ai_provider == "mock" or (warning and "heuristic fallback" in warning.lower()))
            ai_status = "heuristic_fallback" if (used_fb or not provider_obj) else "ai"

            if kind == "video":
                update_job_progress(job_id, "scenes", 60, "Detecting visual scene boundaries...")
                scenes = await asyncio.to_thread(detect_scenes, file_path)

            update_job_progress(job_id, "clips", 70, "Snapping boundaries & rendering platform clips...")
            final_clips, proc_errors = await build_and_render_clips(
                job_id, kind, file_path, out_dir, segments, raw_topics, total_duration, scenes,
                platforms, tone, min_clip_seconds, max_clip_seconds, max_clips, reframe,
                default_speed, platform_speeds, preserve_pitch,
            )

            update_job_progress(job_id, "content", 92, "Generating multi-channel posts, quiz & hooks...")
            extras = await generate_extras(summary, keywords, final_clips, total_duration, purpose, tone) if (segments or final_clips) else None

            update_job_progress(
                job_id,
                stage="finalize",
                progress=100,
                message="All platform assets ready!" if not warning else "Completed with notices — review below.",
                status="completed",
                warning=warning,
                ai_provider=ai_provider,
                ai_model=ai_model,
                ai_status=ai_status,
                speech_detected=speech_detected,
                summary=summary,
                keywords=keywords,
                transcript=segments,
                scenes=scenes,
                topics=raw_topics,
                clips=final_clips,
                extras=extras,
                speed_settings={"default_speed": validate_speed(default_speed), "platform_speeds": {k: validate_speed(v) for k, v in (platform_speeds or {}).items()}, "preserve_pitch": preserve_pitch},
                processing_errors=proc_errors,
                metadata={
                    "duration": total_duration, "original_duration": total_duration,
                    "width": video_meta.get("width", 1920 if kind == "video" else 0),
                    "height": video_meta.get("height", 1080 if kind == "video" else 0),
                    "has_video": video_meta.get("has_video", kind == "video"),
                    "has_audio": video_meta.get("has_audio", kind in {"video", "audio"}),
                    "language": detected_lang,
                },
            )
        except Exception as exc:
            traceback.print_exc()
            update_job_progress(job_id, stage="failed", progress=100, message=f"Pipeline error: {exc}", status="failed", error=str(exc), processing_errors=[str(exc)])
