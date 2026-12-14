import asyncio
import datetime
from pathlib import Path
from typing import Any, Dict, List
from fastapi import APIRouter, HTTPException
from app.models.schemas import SpeedRequest
from app.repositories.job_repo import load_job, save_job
from app.services.media.ffmpeg_ops import (
    apply_speed_to_media,
    calculate_speed_preview,
    generate_clip_srt,
    probe_media,
    render_audio_clip_and_audiogram,
    validate_speed,
)
from app.services.nlp.formatter import PLATFORM_SPECS
from app.utils.storage import get_job_dir, get_output_dir, safe_join, validate_job_id_str

router = APIRouter(prefix="/api/speed", tags=["speed"])


def _resolve_source(job_id: str, job: Dict[str, Any]) -> Path:
    name = Path(job.get("filepath") or job.get("filename") or "").name
    if not name:
        raise HTTPException(status_code=400, detail="Job has no valid source filename.")
    src = safe_join(get_job_dir(job_id), name)
    if not src or not src.is_file():
        raise HTTPException(status_code=404, detail="Source media file not found on disk.")
    return src


@router.post("/preview")
async def preview_speed(req: SpeedRequest):
    job_id = validate_job_id_str(req.job_id)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    try:
        spd = validate_speed(req.speed)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    cid = (req.clip_id or "original").strip()
    if cid == "original":
        dur = float(job.get("metadata", {}).get("original_duration") or job.get("metadata", {}).get("duration") or 0.0)
        if dur <= 0:
            dur = float((await asyncio.to_thread(probe_media, _resolve_source(job_id, job))).get("duration") or 0.0)
    else:
        clip = next((c for c in job.get("clips", []) if c.get("id") == cid), None)
        if not clip:
            raise HTTPException(status_code=404, detail=f"Clip '{cid}' not found.")
        dur = float(clip.get("original_duration") or clip.get("duration") or 0.0)

    return {"job_id": job_id, "clip_id": cid, "platform": req.platform, **calculate_speed_preview(dur, spd, req.platform, req.preserve_pitch)}


@router.post("/apply")
async def apply_speed(req: SpeedRequest):
    job_id = validate_job_id_str(req.job_id)
    job = load_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    kind = job.get("kind", "video")
    if kind not in {"video", "audio"}:
        raise HTTPException(status_code=400, detail=f"Speed control is only supported for video/audio (got '{kind}').")
    try:
        spd = validate_speed(req.speed)
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))

    src = _resolve_source(job_id, job)
    out_dir = get_output_dir(job_id)
    cid = (req.clip_id or "original").strip()
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()

    if cid == "original":
        ext = ".mp3" if kind == "audio" else ".mp4"
        out_name = f"original_speed_{spd:.2f}".replace(".", "_") + ext
        out_path = safe_join(out_dir, out_name)
        if not out_path:
            raise HTTPException(status_code=400, detail="Invalid output path.")
        res = await asyncio.to_thread(apply_speed_to_media, src, out_path, spd, req.preserve_pitch)
        if not res.get("success"):
            raise HTTPException(status_code=500, detail=res.get("error") or "FFmpeg failed.")
        entry = {
            "url": f"/files/{job_id}/{out_name}", "download": f"/api/download/{job_id}/{out_name}",
            "speed": res["speed"], "mode": res["mode"], "original_duration": res["original_duration"],
            "adjusted_duration": res["adjusted_duration"], "preserve_pitch": req.preserve_pitch,
            "speed_processed": res["speed_processed"], "av_sync_diff": res.get("av_sync_diff", 0.0), "updated_at": now_iso,
        }
        job.setdefault("original_speed_outputs", {})[f"{spd:.2f}"] = entry
        job.setdefault("speed_settings", {})["original"] = entry
        job["updated_at"] = now_iso
        save_job(job_id, job)
        return {"success": True, "job_id": job_id, "clip_id": "original", **entry}

    clips: List[Dict[str, Any]] = job.get("clips", [])
    if not clips:
        raise HTTPException(status_code=404, detail="No clips found for this job.")
    targets = clips if cid == "all_clips" else [c for c in clips if c.get("id") == cid]
    if not targets:
        raise HTTPException(status_code=404, detail=f"Clip '{cid}' not found.")

    req_plat = req.platform.strip() if req.platform and req.platform.strip() not in {"", "all"} else None
    if req_plat and req_plat not in PLATFORM_SPECS:
        raise HTTPException(status_code=400, detail=f"Unsupported platform '{req_plat}'.")

    reframe_mode = job.get("pipeline_config", {}).get("reframe", "blur")
    segments = job.get("transcript", [])
    updated: List[Dict[str, Any]] = []

    for clip in targets:
        clip_id_cur = clip["id"]
        clip_dir = safe_join(out_dir, clip_id_cur)
        if not clip_dir:
            raise HTTPException(status_code=400, detail="Invalid clip directory.")
        clip_dir.mkdir(parents=True, exist_ok=True)
        cs, ce = float(clip["start"]), float(clip["end"])
        orig_dur = float(clip.get("original_duration") or (ce - cs))
        pmap = clip.get("platforms", {})
        pids = [req_plat] if req_plat else list(pmap.keys())
        if req_plat and req_plat not in pmap:
            raise HTTPException(status_code=404, detail=f"Platform '{req_plat}' not found on clip '{clip_id_cur}'.")

        for pid in pids:
            spec = PLATFORM_SPECS.get(pid, PLATFORM_SPECS["instagram"])
            if kind == "video":
                out_name = f"clip_{pid}.mp4"
                out_path = safe_join(clip_dir, out_name)
                res = await asyncio.to_thread(apply_speed_to_media, src, out_path, spd, req.preserve_pitch, cs, ce, pid, reframe_mode)
                if not res.get("success"):
                    raise HTTPException(status_code=500, detail=res.get("error") or "FFmpeg failed.")
                pmap[pid]["media"] = {
                    "url": f"/files/{job_id}/{clip_id_cur}/{out_name}?v={int(datetime.datetime.now().timestamp())}",
                    "download": f"/api/download/{job_id}/{clip_id_cur}/{out_name}",
                    "type": "video/mp4", "width": res.get("width") or spec["width"], "height": res.get("height") or spec["height"],
                    "duration": res["adjusted_duration"], "speed": res["speed"], "original_duration": orig_dur,
                    "adjusted_duration": res["adjusted_duration"], "preserve_pitch": req.preserve_pitch,
                    "speed_processed": res["speed_processed"], "av_sync_diff": res.get("av_sync_diff", 0.0),
                    "trimmed": bool(res.get("trimmed", False)), "error": None,
                }
            else:
                out_name = f"audiogram_{pid}.mp4"
                out_path = safe_join(clip_dir, out_name)
                mp3_path = safe_join(clip_dir, "clip.mp3")
                ok, err = await asyncio.to_thread(render_audio_clip_and_audiogram, src, cs, ce, pid, mp3_path, out_path, spd, req.preserve_pitch)
                if not ok:
                    raise HTTPException(status_code=500, detail=err or "Audiogram render failed.")
                meta = await asyncio.to_thread(probe_media, out_path)
                adj = round(float(meta.get("duration") or (orig_dur / spd)), 3)
                pmap[pid]["media"] = {
                    "url": f"/files/{job_id}/{clip_id_cur}/{out_name}?v={int(datetime.datetime.now().timestamp())}",
                    "download": f"/api/download/{job_id}/{clip_id_cur}/{out_name}",
                    "type": "video/mp4", "width": spec["width"], "height": spec["height"], "duration": adj,
                    "speed": spd, "original_duration": orig_dur, "adjusted_duration": adj, "preserve_pitch": req.preserve_pitch,
                    "speed_processed": abs(spd - 1.0) >= 1e-4,
                    "av_sync_diff": round(abs(meta.get("video_duration", 0.0) - meta.get("audio_duration", 0.0)), 3),
                    "trimmed": False, "error": None,
                }

        if req_plat is None:
            if segments:
                srt_p = safe_join(clip_dir, "captions.srt")
                if srt_p:
                    generate_clip_srt(cs, ce, segments, srt_p, speed=spd)
            fm = next((p.get("media") for p in pmap.values() if p.get("media")), None)
            adj_dur = fm["adjusted_duration"] if fm else round(orig_dur / spd, 3)
            clip.update({
                "speed": spd, "original_duration": orig_dur, "adjusted_duration": adj_dur,
                "duration": adj_dur, "preserve_pitch": req.preserve_pitch, "speed_processed": abs(spd - 1.0) >= 1e-4,
            })
        updated.append(clip)

    job.setdefault("speed_settings", {}).setdefault("clips", {})[cid] = {
        "platform": req_plat or "all", "speed": spd, "preserve_pitch": req.preserve_pitch, "updated_at": now_iso,
    }
    job["updated_at"] = now_iso
    save_job(job_id, job)

    target_media = updated[0].get("platforms", {}).get(req_plat, {}).get("media") if (len(updated) == 1 and req_plat) else None
    return {
        "success": True, "job_id": job_id, "clip_id": cid, "platform": req_plat or "all",
        "speed": spd, "preserve_pitch": req.preserve_pitch, "speed_processed": abs(spd - 1.0) >= 1e-4,
        "original_duration": target_media["original_duration"] if target_media else updated[0]["original_duration"],
        "adjusted_duration": target_media["adjusted_duration"] if target_media else updated[0]["adjusted_duration"],
        "media": target_media, "clips": updated,
    }
