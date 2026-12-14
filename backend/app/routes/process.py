import datetime
from pathlib import Path
from fastapi import APIRouter, BackgroundTasks, HTTPException
from app.models.schemas import AnalyzeRetryRequest, ProcessRequest, RegenerateClipsRequest
from app.repositories.job_repo import load_job, save_job
from app.services.ai_providers import get_ai_provider, get_ai_status
from app.services.nlp.analyzer import analyze_transcript
from app.services.nlp.extras import generate_extras
from app.services.pipeline import build_and_render_clips, run_pipeline
from app.utils.storage import get_job_dir, get_output_dir, safe_join, validate_job_id_str

router = APIRouter(prefix="/api", tags=["process"])


@router.post("/process")
async def trigger_process(req: ProcessRequest, background_tasks: BackgroundTasks):
    job_id = validate_job_id_str(req.job_id)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job.get("status") == "processing":
        return {"job_id": job_id, "status": "processing", "message": "Job is already processing."}

    job["status"] = "processing"
    job["stage"] = "queued"
    job["progress"] = 5
    job["message"] = "Processing queued..."
    save_job(job_id, job)

    background_tasks.add_task(
        run_pipeline,
        job_id=job_id,
        platforms=req.platforms,
        purpose=req.purpose,
        tone=req.tone,
        language=req.language,
        max_clips=req.max_clips,
        min_clip_seconds=req.min_clip_seconds,
        max_clip_seconds=req.max_clip_seconds,
        reframe=req.reframe,
        default_speed=req.default_speed,
        platform_speeds=req.platform_speeds,
        preserve_pitch=req.preserve_pitch,
    )
    return {"job_id": job_id, "status": "processing", "message": "Pipeline initiated successfully."}


@router.get("/status/{job_id}")
async def get_job_status(job_id: str):
    job_id = validate_job_id_str(job_id)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return {
        "job_id": job["job_id"],
        "status": job.get("status", "pending"),
        "stage": job.get("stage", "uploaded"),
        "progress": job.get("progress", 0),
        "message": job.get("message", ""),
        "warning": job.get("warning"),
        "error": job.get("error"),
        "ai_provider": job.get("ai_provider"),
        "ai_model": job.get("ai_model"),
        "ai_status": job.get("ai_status"),
    }


@router.get("/ai/status")
async def ai_status(verify: bool = True):
    return await get_ai_status(verify_live=verify)


@router.post("/clips/regenerate")
async def regenerate_clips(req: RegenerateClipsRequest):
    job_id = validate_job_id_str(req.job_id)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    segments = job.get("transcript", [])
    if not segments:
        raise HTTPException(status_code=400, detail="No transcript segments exist for this job.")
    if req.min_clip_seconds >= req.max_clip_seconds:
        raise HTTPException(status_code=400, detail="min_clip_seconds must be less than max_clip_seconds.")

    cfg = job.get("pipeline_config", {})
    platforms = req.platforms or cfg.get("platforms") or ["instagram", "youtube", "x", "linkedin"]
    tone = req.tone or cfg.get("tone") or "educational"
    language = req.language or cfg.get("language") or "english"
    purpose = cfg.get("purpose") or "general"
    reframe = req.reframe or cfg.get("reframe") or "blur"
    default_speed = cfg.get("default_speed", 1.0)
    platform_speeds = req.platform_speeds if req.platform_speeds is not None else cfg.get("platform_speeds", {})
    preserve_pitch = req.preserve_pitch if req.preserve_pitch is not None else cfg.get("preserve_pitch", True)

    raw_topics = job.get("topics") or []
    warning = job.get("warning")
    if not raw_topics:
        analysis, warning = await analyze_transcript(
            segments, purpose, tone, language, req.min_clip_seconds, req.max_clip_seconds, req.max_clips,
            source_filename=str(job.get("filename") or ""),
        )
        raw_topics = analysis.get("topics", [])
        job["topics"] = raw_topics

    filters = [f.strip().lower() for f in req.topic_filter if f and f.strip()]
    filtered = raw_topics
    if filters:
        filtered = [
            t for t in raw_topics
            if any(flt in f"{t.get('topic', '')} {t.get('subtopic', '')} {t.get('title', '')} {' '.join(t.get('keywords', []))}".lower() for flt in filters)
        ]
        if not filtered:
            raise HTTPException(status_code=404, detail=f"No detected topics matched filter: {', '.join(req.topic_filter)}")

    src_name = Path(job.get("filepath") or job.get("filename") or "").name
    src_path = safe_join(get_job_dir(job_id), src_name) if src_name else Path("")
    total_duration = float(job.get("metadata", {}).get("original_duration") or segments[-1]["end"])

    final_clips, proc_errors = await build_and_render_clips(
        job_id, job.get("kind", "video"), src_path, get_output_dir(job_id), segments, filtered, total_duration,
        job.get("scenes", []), platforms, tone, req.min_clip_seconds, req.max_clip_seconds, req.max_clips,
        reframe, default_speed, platform_speeds, preserve_pitch,
    )
    extras = await generate_extras(job.get("summary") or "", job.get("keywords") or [], final_clips, total_duration, purpose, tone)

    job.update({
        "clips": final_clips,
        "extras": extras,
        "warning": warning,
        "processing_errors": proc_errors,
        "pipeline_config": {
            **cfg, "platforms": platforms, "tone": tone, "language": language, "reframe": reframe,
            "min_clip_seconds": req.min_clip_seconds, "max_clip_seconds": req.max_clip_seconds,
            "max_clips": req.max_clips, "platform_speeds": platform_speeds, "preserve_pitch": preserve_pitch,
        },
        "stage": "finalize", "progress": 100, "status": "completed",
        "message": f"Regenerated {len(final_clips)} clips.",
        "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    })
    save_job(job_id, job)
    return {"success": True, "job_id": job_id, "clips": final_clips, "extras": extras, "warning": warning, "processing_errors": proc_errors}


@router.post("/analyze/retry")
async def retry_ai_analysis(req: AnalyzeRetryRequest):
    job_id = validate_job_id_str(req.job_id)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    segments = job.get("transcript", [])
    if not segments:
        raise HTTPException(status_code=400, detail="No transcript segments available for this job.")
    provider = get_ai_provider()
    if provider is None:
        raise HTTPException(status_code=400, detail="No AI API key configured.")

    cfg = job.get("pipeline_config", {})
    purpose = req.purpose or cfg.get("purpose") or "general"
    tone = req.tone or cfg.get("tone") or "educational"
    language = req.language or cfg.get("language") or "english"
    min_s = req.min_clip_seconds or cfg.get("min_clip_seconds") or 15
    max_s = req.max_clip_seconds or cfg.get("max_clip_seconds") or 60
    max_c = req.max_clips or cfg.get("max_clips") or 5

    checked = await provider.check_model_availability(timeout=8.0)
    model_name = checked.get("selected_model") or provider.get_selected_model()
    analysis, warning = await analyze_transcript(
        segments, purpose, tone, language, min_s, max_s, max_c,
        source_filename=str(job.get("filename") or ""),
    )
    used_fb = bool(warning and "heuristic fallback" in warning.lower())
    ai_status_str = "heuristic_fallback" if used_fb else "ai"

    src_name = Path(job.get("filepath") or job.get("filename") or "").name
    src_path = safe_join(get_job_dir(job_id), src_name) if src_name else Path("")
    total_duration = float(job.get("metadata", {}).get("original_duration") or segments[-1]["end"])
    final_clips, proc_errors = await build_and_render_clips(
        job_id, job.get("kind", "video"), src_path, get_output_dir(job_id), segments, analysis.get("topics", []),
        total_duration, job.get("scenes", []), cfg.get("platforms") or ["instagram", "youtube", "x", "linkedin"],
        tone, min_s, max_s, max_c, cfg.get("reframe") or "blur",
        cfg.get("default_speed", 1.0), cfg.get("platform_speeds", {}), cfg.get("preserve_pitch", True),
    )
    extras = await generate_extras(analysis.get("summary") or "", analysis.get("keywords") or [], final_clips, total_duration, purpose, tone)

    job.update({
        "ai_provider": provider.name, "ai_model": model_name, "ai_status": ai_status_str,
        "summary": analysis.get("summary"), "keywords": analysis.get("keywords", []),
        "topics": analysis.get("topics", []), "clips": final_clips, "extras": extras,
        "warning": warning, "processing_errors": proc_errors,
        "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    })
    save_job(job_id, job)
    return {
        "success": not used_fb, "job_id": job_id, "ai_provider": provider.name, "ai_model": model_name,
        "ai_status": ai_status_str, "warning": warning, "summary": job["summary"], "keywords": job["keywords"],
        "clips": final_clips, "extras": extras,
    }
