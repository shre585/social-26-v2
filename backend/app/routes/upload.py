import asyncio
import datetime
import ipaddress
import shutil
import socket
from pathlib import Path
from urllib.parse import urlparse
from fastapi import APIRouter, File, HTTPException, UploadFile
from app.config import settings
from app.models.schemas import UploadResponse, UploadUrlRequest
from app.repositories.job_repo import save_job
from app.services.media.ffmpeg_ops import probe_media
from app.utils.storage import generate_job_id, get_job_dir, get_kind_from_filename

router = APIRouter(prefix="/api", tags=["upload"])


def _validate_public_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise HTTPException(status_code=400, detail="Invalid URL. Must start with http:// or https://.")
    host = parsed.hostname.lower()
    if host in {"localhost", "127.0.0.1", "0.0.0.0", "::1", "metadata.google.internal"}:
        raise HTTPException(status_code=400, detail="Private or local URLs are not permitted.")
    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_multicast:
            raise HTTPException(status_code=400, detail="Private or internal IP URLs are not permitted.")
    except ValueError:
        try:
            for _, _, _, _, sockaddr in socket.getaddrinfo(host, None):
                ip_val = ipaddress.ip_address(sockaddr[0])
                if ip_val.is_private or ip_val.is_loopback or ip_val.is_link_local:
                    raise HTTPException(status_code=400, detail="URL resolves to a restricted private IP address.")
        except HTTPException:
            raise
        except Exception:
            pass
    return url


def _build_initial_job(job_id: str, kind: str, filename: str, filepath: Path, size_mb: float, media_meta: dict, source_url: str = None) -> dict:
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    return {
        "job_id": job_id,
        "kind": kind,
        "filename": filename,
        "filepath": str(filepath),
        "source_url": source_url,
        "status": "pending",
        "stage": "uploaded",
        "progress": 0,
        "message": "Uploaded successfully. Configure settings and click Repurpose.",
        "error": None,
        "warning": None,
        "ai_provider": settings.active_llm_provider,
        "ai_model": None,
        "ai_status": "pending",
        "speech_detected": True,
        "created_at": now_iso,
        "updated_at": now_iso,
        "metadata": {
            "size_mb": size_mb,
            "source_url": source_url,
            "duration": media_meta.get("duration", 0.0),
            "original_duration": media_meta.get("duration", 0.0),
            "width": media_meta.get("width", 0),
            "height": media_meta.get("height", 0),
            "has_video": media_meta.get("has_video", kind == "video"),
            "has_audio": media_meta.get("has_audio", kind in {"video", "audio"}),
        },
        "pipeline_config": {},
        "transcript": [],
        "scenes": [],
        "topics": [],
        "summary": None,
        "keywords": [],
        "clips": [],
        "extras": None,
        "speed_settings": {},
        "original_speed_outputs": {},
        "processing_errors": [],
    }


@router.post("/upload", response_model=UploadResponse)
async def upload_file(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Uploaded file has no filename.")
    kind = get_kind_from_filename(file.filename)
    job_id = generate_job_id()
    job_dir = get_job_dir(job_id)
    safe_name = Path(file.filename).name.replace(" ", "_")
    target_path = job_dir / safe_name

    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    total_bytes = 0
    try:
        with open(target_path, "wb") as out_f:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    out_f.close()
                    shutil.rmtree(job_dir, ignore_errors=True)
                    raise HTTPException(status_code=413, detail=f"File exceeds maximum upload limit of {settings.MAX_UPLOAD_MB}MB.")
                await asyncio.to_thread(out_f.write, chunk)
    except HTTPException:
        raise
    except Exception as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"Upload failed: {exc}")
    finally:
        await file.close()

    size_mb = round(total_bytes / (1024 * 1024), 2)
    media_meta = (await asyncio.to_thread(probe_media, target_path)) if kind in {"video", "audio"} else {}
    save_job(job_id, _build_initial_job(job_id, kind, safe_name, target_path, size_mb, media_meta))
    return UploadResponse(
        job_id=job_id,
        filename=safe_name,
        kind=kind,
        size_mb=size_mb,
        duration=media_meta.get("duration", 0.0) if media_meta else None,
        message="Upload complete",
    )


@router.post("/upload-url", response_model=UploadResponse)
async def upload_from_url(req: UploadUrlRequest):
    url = _validate_public_url(req.url.strip())
    job_id = generate_job_id()
    job_dir = get_job_dir(job_id)

    try:
        import yt_dlp
    except ImportError:
        raise HTTPException(status_code=501, detail="yt-dlp is not installed on server.")

    ydl_opts = {
        "format": "bestvideo[height<=720]+bestaudio/best[height<=720]/best",
        "outtmpl": str(job_dir / "%(title).50s.%(ext)s"),
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "max_filesize": settings.MAX_UPLOAD_MB * 1024 * 1024,
    }

    def _download() -> Path:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            p = Path(ydl.prepare_filename(info))
            if not p.exists():
                matches = list(job_dir.glob("*.*"))
                if matches:
                    p = matches[0]
            return p

    try:
        target_path = await asyncio.to_thread(_download)
    except Exception as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"Failed to download URL: {exc}")

    if not target_path.exists():
        raise HTTPException(status_code=500, detail="Downloaded media file missing.")

    size_mb = round(target_path.stat().st_size / (1024 * 1024), 2)
    kind = get_kind_from_filename(target_path.name)
    media_meta = (await asyncio.to_thread(probe_media, target_path)) if kind in {"video", "audio"} else {}
    save_job(job_id, _build_initial_job(job_id, kind, target_path.name, target_path, size_mb, media_meta, source_url=url))
    return UploadResponse(
        job_id=job_id,
        filename=target_path.name,
        kind=kind,
        size_mb=size_mb,
        duration=media_meta.get("duration", 0.0) if media_meta else None,
        message="URL downloaded successfully",
    )
