import json
from typing import Any, Dict, List, Optional
from app.database import SessionLocal, get_db_engine_name, init_db
from app.models.db_models import ClipORM, JobORM
from app.utils.storage import get_job_dir


def _write_disk_mirror(job_id: str, data: Dict[str, Any]) -> None:
    """Keep atomic job.json mirror alongside primary DB persistence."""
    job_dir = get_job_dir(job_id)
    job_file = job_dir / "job.json"
    tmp_file = job_dir / "job.json.tmp"
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    if tmp_file.exists():
        tmp_file.replace(job_file)


def save_job(job_id: str, data: Dict[str, Any]) -> None:
    """Atomically upsert job metadata, full payload, and child clip records via SQLAlchemy."""
    _write_disk_mirror(job_id, data)
    clips = data.get("clips") or []
    cfg = data.get("pipeline_config") or {}
    meta = data.get("metadata") or {}
    serialized = json.dumps(data, ensure_ascii=False)

    with SessionLocal() as db:
        record = db.get(JobORM, job_id)
        fields = {
            "filename": str(data.get("filename") or ""),
            "kind": str(data.get("kind") or "video"),
            "purpose": str(cfg.get("purpose") or "general"),
            "status": str(data.get("status") or "pending"),
            "stage": str(data.get("stage") or "uploaded"),
            "progress": int(data.get("progress") or 0),
            "message": str(data.get("message") or ""),
            "error": data.get("error"),
            "warning": data.get("warning"),
            "ai_provider": str(data.get("ai_provider") or "mock"),
            "ai_model": data.get("ai_model"),
            "ai_status": str(data.get("ai_status") or "pending"),
            "clip_count": len(clips),
            "duration": float(meta.get("original_duration") or meta.get("duration") or 0.0),
            "created_at": str(data.get("created_at") or ""),
            "updated_at": str(data.get("updated_at") or ""),
            "data_json": serialized,
        }
        if record is None:
            record = JobORM(job_id=job_id, **fields)
            db.add(record)
        else:
            for k, v in fields.items():
                setattr(record, k, v)

        db.query(ClipORM).filter(ClipORM.job_id == job_id).delete()
        for clip in clips:
            db.add(
                ClipORM(
                    job_id=job_id,
                    clip_id=str(clip.get("id") or ""),
                    topic=str(clip.get("topic") or "")[:255],
                    subtopic=str(clip.get("subtopic") or "")[:255],
                    title=str(clip.get("title") or "")[:255],
                    start_sec=float(clip.get("start") or 0.0),
                    end_sec=float(clip.get("end") or 0.0),
                    duration=float(clip.get("duration") or 0.0),
                    speed=float(clip.get("speed") or 1.0),
                    score=float(clip.get("score") or 0.0),
                    preserve_pitch=bool(clip.get("preserve_pitch", True)),
                )
            )
        db.commit()


def load_job(job_id: str) -> Optional[Dict[str, Any]]:
    """Fetch job JSON from SQLAlchemy, falling back to disk job.json if needed."""
    with SessionLocal() as db:
        record = db.get(JobORM, job_id)
        if record is not None:
            return json.loads(record.data_json)

    job_file = get_job_dir(job_id) / "job.json"
    if not job_file.exists():
        return None
    try:
        with open(job_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        save_job(job_id, data)
        return data
    except Exception:
        return None


def list_jobs_summary() -> List[Dict[str, Any]]:
    """Return ordered list of jobs for the Dashboard from SQLAlchemy."""
    with SessionLocal() as db:
        rows = db.query(JobORM).order_by(JobORM.created_at.desc()).all()
        return [
            {
                "job_id": r.job_id,
                "filename": r.filename,
                "kind": r.kind,
                "purpose": r.purpose,
                "status": r.status,
                "stage": r.stage,
                "progress": r.progress,
                "message": r.message,
                "ai_provider": r.ai_provider,
                "ai_model": r.ai_model,
                "clip_count": r.clip_count,
                "created_at": r.created_at,
                "updated_at": r.updated_at,
            }
            for r in rows
        ]


def delete_job_record(job_id: str) -> None:
    """Remove job, cascaded clip rows, and disk job.json mirror."""
    with SessionLocal() as db:
        record = db.get(JobORM, job_id)
        if record is not None:
            db.delete(record)
            db.commit()
    try:
        job_file = get_job_dir(job_id) / "job.json"
        if job_file.exists():
            job_file.unlink()
    except Exception:
        pass


def get_db_stats() -> Dict[str, Any]:
    """Return engine type and row counts for diagnostics."""
    with SessionLocal() as db:
        return {
            "engine": get_db_engine_name(),
            "jobs_count": int(db.query(JobORM).count()),
            "clips_count": int(db.query(ClipORM).count()),
        }


init_db()
