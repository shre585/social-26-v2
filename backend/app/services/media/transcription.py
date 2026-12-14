import gc
import logging
import subprocess
import wave
from pathlib import Path
from typing import Any, Dict, List, Tuple
import numpy as np
from app.config import settings
from app.services.media.ffmpeg_ops import probe_media

logger = logging.getLogger("repurposer.transcription")


def _load_audio_16k_mono(audio_path: Path) -> np.ndarray:
    if audio_path.suffix.lower() == ".wav":
        try:
            with wave.open(str(audio_path), "rb") as wf:
                if wf.getnchannels() == 1 and wf.getframerate() == 16000 and wf.getsampwidth() == 2:
                    frames = wf.readframes(wf.getnframes())
                    return np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
        except Exception:
            pass

    cmd = [
        settings.FFMPEG_BIN, "-nostdin", "-threads", str(settings.FFMPEG_THREADS),
        "-i", str(audio_path), "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-",
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300, shell=False)
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError(f"FFmpeg decode failed: {proc.stderr.decode('utf-8', errors='replace')[:200]}")
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def transcribe_audio_detailed(wav_path: Path) -> Tuple[List[Dict[str, Any]], str, Dict[str, Any]]:
    """Transcribe speech using faster-whisper and free model memory immediately afterward."""
    if not wav_path.exists() or not probe_media(wav_path).get("has_audio", False):
        return [], "unknown", {"speech_detected": False, "stt_engine": "none", "reason": "No audio stream detected."}

    segments_result: List[Dict[str, Any]] = []
    detected_lang = "en"
    try:
        from faster_whisper import WhisperModel
        audio_array = _load_audio_16k_mono(wav_path)
        if audio_array.size == 0:
            return [], "unknown", {"speech_detected": False, "stt_engine": "faster-whisper", "reason": "Audio stream is empty."}

        model = WhisperModel(
            settings.WHISPER_MODEL,
            device=settings.WHISPER_DEVICE,
            compute_type=settings.WHISPER_COMPUTE,
            cpu_threads=settings.WHISPER_THREADS,
            num_workers=1,
        )
        segments, info = model.transcribe(audio_array, vad_filter=settings.WHISPER_VAD)
        detected_lang = info.language or "en"
        for seg in segments:
            text = (seg.text or "").strip()
            if text:
                segments_result.append({"start": round(float(seg.start), 2), "end": round(float(seg.end), 2), "text": text})

        del model
        del audio_array
        gc.collect()

        if not segments_result:
            return [], detected_lang, {"speech_detected": False, "stt_engine": "faster-whisper", "reason": "No spoken speech detected in this media."}
        return segments_result, detected_lang, {"speech_detected": True, "stt_engine": "faster-whisper", "reason": None}
    except ImportError:
        return [], "unknown", {"speech_detected": False, "stt_engine": "unavailable", "reason": "faster-whisper is not installed."}
    except Exception as exc:
        logger.error("Transcription failed: %s", exc)
        return [], "unknown", {"speech_detected": False, "stt_engine": "faster-whisper", "reason": f"Speech transcription failed: {exc}"}
