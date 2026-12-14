import re
import secrets
import subprocess
from pathlib import Path
from typing import Optional, Tuple
from fastapi import HTTPException
from app.config import settings

JOB_ID_REGEX = re.compile(r"^[a-f0-9]{12}$")

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a"}
DOCUMENT_EXTS = {".pdf", ".docx"}
TEXT_EXTS = {".txt", ".md"}


def generate_job_id() -> str:
    """Generate a unique 12-character hex job ID."""
    return secrets.token_hex(6)


def validate_job_id_str(job_id: str) -> str:
    """Validate 12-hex job ID and raise HTTP 400 on invalid input."""
    if not job_id or not JOB_ID_REGEX.match(job_id):
        raise HTTPException(status_code=400, detail="Invalid job ID format. Must be 12 hex characters.")
    return job_id


def get_job_dir(job_id: str) -> Path:
    """Return and ensure the job's upload directory."""
    valid_id = validate_job_id_str(job_id)
    path = settings.UPLOAD_DIR / valid_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_output_dir(job_id: str) -> Path:
    """Return and ensure the job's output directory."""
    valid_id = validate_job_id_str(job_id)
    path = settings.OUTPUT_DIR / valid_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_kind_from_filename(filename: str) -> str:
    """Classify uploaded media/document extension or reject unsupported types with 415."""
    ext = Path(filename).suffix.lower()
    if ext in VIDEO_EXTS:
        return "video"
    if ext in AUDIO_EXTS:
        return "audio"
    if ext in DOCUMENT_EXTS:
        return "document"
    if ext in TEXT_EXTS:
        return "text"
    allowed = ", ".join(sorted(VIDEO_EXTS | AUDIO_EXTS | DOCUMENT_EXTS | TEXT_EXTS))
    raise HTTPException(status_code=415, detail=f"Unsupported file format '{ext}'. Allowed: {allowed}")


def safe_join(base_dir: Path, untrusted_path: str) -> Optional[Path]:
    """Resolve a path strictly confined within base_dir to prevent traversal."""
    try:
        base = base_dir.resolve()
        cleaned = re.sub(r"^[/\\]+", "", untrusted_path).replace("\\", "/")
        target = (base / cleaned).resolve()
        if base in target.parents or target == base:
            return target
        return None
    except Exception:
        return None


def run_subprocess(cmd: list, timeout: int = 600) -> Tuple[int, str, str]:
    """Execute a subprocess safely without shell=True."""
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
            shell=False,
        )
        return proc.returncode, proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        return -1, "", f"Command timed out after {timeout} seconds"
    except Exception as exc:
        return -1, "", str(exc)


def seconds_to_srt_time(seconds: float) -> str:
    """Format seconds float as HH:MM:SS,mmm for SubRip SRT subtitles."""
    ms_total = max(0, int(round(seconds * 1000)))
    hrs, rem = divmod(ms_total, 3600000)
    mins, rem = divmod(rem, 60000)
    secs, ms = divmod(rem, 1000)
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"
