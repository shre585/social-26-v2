import shutil
import zipfile
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from app.config import settings
from app.database import check_db_connectivity
from app.models.schemas import JobRecord, PlatformsResponse, PlatformSpec, UpdateClipContentRequest
from app.repositories.job_repo import delete_job_record, get_db_stats, list_jobs_summary, load_job, save_job
from app.services.nlp.formatter import PLATFORM_SPECS, compose_post
from app.utils.storage import get_job_dir, get_output_dir, safe_join, validate_job_id_str

router = APIRouter(prefix="/api", tags=["results"])


@router.get("/health")
async def health_check():
    db_ok = check_db_connectivity()
    stats = get_db_stats() if db_ok else {"engine": "unavailable", "jobs_count": 0, "clips_count": 0}
    return {
        "status": "ok" if db_ok else "degraded",
        "database": stats["engine"],
        "database_connected": db_ok,
        "db_jobs_count": stats["jobs_count"],
        "llm_provider": settings.active_llm_provider,
        "ai_enabled": settings.is_ai_enabled,
        "whisper_model": settings.WHISPER_MODEL,
        "ffmpeg": settings.FFMPEG_BIN,
    }


@router.get("/platforms", response_model=PlatformsResponse)
async def get_platforms():
    specs = [
        PlatformSpec(
            id=v["id"], label=v["label"], emoji=v["emoji"], aspect=v["aspect"],
            width=v["width"], height=v["height"], max_seconds=v["max_seconds"],
            caption_limit=v.get("caption_limit"), title_limit=v.get("title_limit"),
            post_limit=v.get("post_limit"), hashtag_limit=v["hashtag_limit"],
            best_times=v["best_times"], tip=v["tip"],
        )
        for v in PLATFORM_SPECS.values()
    ]
    return PlatformsResponse(platforms=specs, ai_enabled=settings.is_ai_enabled, provider=settings.active_llm_provider)


@router.get("/jobs")
async def list_jobs():
    return {"jobs": list_jobs_summary()}


@router.get("/results/{job_id}", response_model=JobRecord)
async def get_job_results(job_id: str):
    job_id = validate_job_id_str(job_id)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@router.delete("/results/{job_id}")
async def delete_job(job_id: str):
    job_id = validate_job_id_str(job_id)
    shutil.rmtree(settings.UPLOAD_DIR / job_id, ignore_errors=True)
    shutil.rmtree(settings.OUTPUT_DIR / job_id, ignore_errors=True)
    delete_job_record(job_id)
    return {"message": f"Job {job_id} deleted successfully."}


@router.put("/results/{job_id}/clips/{clip_id}/{platform_id}")
async def update_clip_content(job_id: str, clip_id: str, platform_id: str, req: UpdateClipContentRequest):
    job_id = validate_job_id_str(job_id)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    clip = next((c for c in job.get("clips", []) if c.get("id") == clip_id), None)
    if not clip:
        raise HTTPException(status_code=404, detail=f"Clip {clip_id} not found.")
    if platform_id not in clip.get("platforms", {}):
        raise HTTPException(status_code=404, detail=f"Platform {platform_id} not found.")

    cur = clip["platforms"][platform_id].get("content", {})
    recomposed = compose_post(
        platform_id=platform_id,
        title=req.title if req.title is not None else cur.get("title", ""),
        caption=req.caption if req.caption is not None else cur.get("caption", ""),
        hashtags=req.hashtags if req.hashtags is not None else cur.get("hashtags", []),
    )
    clip["platforms"][platform_id]["content"] = recomposed
    save_job(job_id, job)
    return {"message": "Content updated successfully", "content": recomposed}


@router.get("/download/{job_id}/{file_path:path}")
async def download_file(job_id: str, file_path: str):
    job_id = validate_job_id_str(job_id)
    target = safe_join(get_output_dir(job_id), file_path)
    if not target or not target.is_file():
        target = safe_join(get_job_dir(job_id), file_path)
    if not target or not target.is_file():
        raise HTTPException(status_code=404, detail="Requested file not found.")
    return FileResponse(path=str(target), filename=target.name, media_type="application/octet-stream")


@router.get("/download-all/{job_id}")
async def download_all_zip(job_id: str):
    job_id = validate_job_id_str(job_id)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    out_dir = get_output_dir(job_id)
    zip_path = out_dir / f"repurposed_{job_id}.zip"

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for file in out_dir.rglob("*"):
            if file.is_file() and file.name != zip_path.name:
                zf.write(file, arcname=f"media/{file.relative_to(out_dir)}")
        extras = job.get("extras") or {}
        if extras.get("blog"):
            zf.writestr("posts/blog_post.md", extras["blog"])
        if extras.get("x_thread"):
            zf.writestr("posts/x_twitter_thread.txt", "\n\n---\n\n".join(extras["x_thread"]))
        if extras.get("linkedin_post"):
            zf.writestr("posts/linkedin_post.txt", extras["linkedin_post"])
        if extras.get("youtube_chapters"):
            zf.writestr("posts/youtube_chapters.txt", "\n".join(extras["youtube_chapters"]))
        if extras.get("newsletter_edition"):
            zf.writestr("posts/newsletter_edition.txt", extras["newsletter_edition"])
        for clip in job.get("clips", []):
            cid = clip.get("id", "clip")
            for pid, pdata in clip.get("platforms", {}).items():
                zf.writestr(f"posts/{cid}_{pid}.txt", pdata.get("content", {}).get("text", ""))
        segs = job.get("transcript", [])
        if segs:
            zf.writestr("transcript.txt", "\n".join(f"[{s.get('start', 0):.2f} - {s.get('end', 0):.2f}] {s.get('text', '')}" for s in segs))

    return FileResponse(path=str(zip_path), filename=f"repurposed_{job_id}.zip", media_type="application/zip")
