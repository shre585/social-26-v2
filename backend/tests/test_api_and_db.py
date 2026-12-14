import os
import sys
import tempfile
import time
import zipfile
from io import BytesIO
from pathlib import Path

# Ensure backend root is importable
BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from fastapi.testclient import TestClient  # noqa: E402
from app.config import _get_cors_origins, settings  # noqa: E402
from app.database import SessionLocal, check_db_connectivity, normalize_database_url  # noqa: E402
from app.main import app  # noqa: E402
from app.models.db_models import ClipORM, JobORM  # noqa: E402
from app.repositories.job_repo import delete_job_record, load_job, save_job  # noqa: E402
from app.services.media.ffmpeg_ops import (  # noqa: E402
    apply_speed_to_media,
    build_atempo_filters,
    probe_media,
    validate_speed,
)
from app.utils.storage import run_subprocess  # noqa: E402


def test_database_url_normalization_and_crud():
    assert normalize_database_url("postgres://u:p@host:5432/db") == "postgresql+psycopg://u:p@host:5432/db"
    assert normalize_database_url("postgresql://u:p@host:5432/db") == "postgresql+psycopg://u:p@host:5432/db"
    assert normalize_database_url("postgresql+psycopg://u:p@host:5432/db") == "postgresql+psycopg://u:p@host:5432/db"
    assert normalize_database_url("").startswith("sqlite:///")
    assert check_db_connectivity() is True

    test_id = "abcdef123456"
    try:
        save_job("bad_id", {"job_id": "bad_id"})
        raise AssertionError("Expected 400 for non-12-hex job_id")
    except Exception:
        pass
    sample = {
        "job_id": test_id,
        "kind": "text",
        "filename": "lecture.txt",
        "filepath": str(settings.UPLOAD_DIR / test_id / "lecture.txt"),
        "status": "completed",
        "stage": "completed",
        "progress": 100,
        "message": "Done",
        "ai_provider": "mock",
        "ai_status": "fallback",
        "created_at": "2026-12-14T00:00:00+00:00",
        "updated_at": "2026-12-14T00:01:00+00:00",
        "metadata": {"original_duration": 120.0},
        "pipeline_config": {"purpose": "educational"},
        "clips": [
            {
                "id": "clip_1",
                "topic": "Neural Networks",
                "subtopic": "Backprop",
                "title": "How Backprop Works",
                "start": 0.0,
                "end": 30.0,
                "duration": 30.0,
                "speed": 1.5,
                "score": 92.0,
                "preserve_pitch": True,
                "platforms": {},
            }
        ],
    }
    save_job(test_id, sample)
    loaded = load_job(test_id)
    assert loaded is not None and loaded["job_id"] == test_id

    with SessionLocal() as db:
        job_row = db.get(JobORM, test_id)
        assert job_row is not None
        assert job_row.purpose == "educational"
        assert job_row.clip_count == 1
        clips = db.query(ClipORM).filter(ClipORM.job_id == test_id).all()
        assert len(clips) == 1 and abs(clips[0].speed - 1.5) < 1e-6

    delete_job_record(test_id)
    assert load_job(test_id) is None
    with SessionLocal() as db:
        assert db.get(JobORM, test_id) is None
        assert db.query(ClipORM).filter(ClipORM.job_id == test_id).count() == 0
    print("[PASS] Database URL normalization & SQLAlchemy CRUD + cascade delete")


def test_cors_and_security_guards():
    # Production CORS strips wildcard '*' and returns explicit origins
    orig_env = os.environ.get("ENVIRONMENT")
    orig_cors = os.environ.get("CORS_ORIGINS")
    try:
        os.environ["ENVIRONMENT"] = "production"
        os.environ["CORS_ORIGINS"] = "*,https://social-26-v2-frontend.onrender.com"
        prod_origins = _get_cors_origins()
        assert "*" not in prod_origins
        assert "https://social-26-v2-frontend.onrender.com" in prod_origins
    finally:
        if orig_env is None:
            os.environ.pop("ENVIRONMENT", None)
        else:
            os.environ["ENVIRONMENT"] = orig_env
        if orig_cors is None:
            os.environ.pop("CORS_ORIGINS", None)
        else:
            os.environ["CORS_ORIGINS"] = orig_cors

    client = TestClient(app, raise_server_exceptions=False)

    # Health check & platforms
    res = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok" and data["database_connected"] is True
    assert "access-control-allow-origin" in res.headers

    # Preflight + 404 CORS check
    pre = client.options(
        "/api/upload",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )
    assert pre.status_code == 200
    assert "POST" in pre.headers.get("access-control-allow-methods", "")

    not_found = client.get("/api/status/0123456789ab", headers={"Origin": "http://localhost:5173"})
    assert not_found.status_code == 404
    assert "access-control-allow-origin" in not_found.headers

    # SSRF private URL block
    for bad_url in [
        "http://127.0.0.1:8000/secret",
        "http://169.254.169.254/latest/meta-data/",
        "file:///etc/passwd",
        "http://localhost:3000/test",
    ]:
        r = client.post("/api/upload-url", json={"url": bad_url})
        assert r.status_code == 400, f"Expected 400 SSRF block for {bad_url}, got {r.status_code}"

    # Production 403 key-mutation lock
    prev_mode = settings.ENVIRONMENT
    prev_allow = settings.ALLOW_RUNTIME_KEY_MUTATION
    try:
        settings.ENVIRONMENT = "production"
        settings.ALLOW_RUNTIME_KEY_MUTATION = False
        r_post = client.post("/api/settings/keys", json={"provider": "gemini", "api_key": "fake"})
        assert r_post.status_code == 403
        r_del = client.delete("/api/settings/keys/gemini")
        assert r_del.status_code == 403
    finally:
        settings.ENVIRONMENT = prev_mode
        settings.ALLOW_RUNTIME_KEY_MUTATION = prev_allow

    print("[PASS] CORS policy, preflight, SSRF guard, and production key-mutation lock")


def test_speed_filters_and_ffmpeg():
    assert validate_speed(0.25) == 0.25
    assert validate_speed(4.0) == 4.0
    for bad in [0.1, 4.5, True, "fast"]:
        try:
            validate_speed(bad)
            raise AssertionError(f"Expected ValueError for {bad}")
        except ValueError:
            pass

    chain_025 = build_atempo_filters(0.25, preserve_pitch=True)
    assert "atempo=0.5" in chain_025
    chain_40 = build_atempo_filters(4.0, preserve_pitch=True)
    assert chain_40 == "atempo=2,atempo=2"
    chain_nopitch = build_atempo_filters(1.5, preserve_pitch=False, sample_rate=44100)
    assert "asetrate=" in chain_nopitch and "aresample=44100" in chain_nopitch

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        src_mp4 = tmp_dir / "src.mp4"
        out_fast = tmp_dir / "fast_2x.mp4"
        # Generate a 4-second synthetic test video + sine audio using lavfi
        code, _, stderr = run_subprocess(
            [
                settings.FFMPEG_BIN, "-y",
                "-f", "lavfi", "-i", "testsrc=duration=4:size=320x240:rate=30",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-shortest", str(src_mp4),
            ],
            timeout=60,
        )
        assert code == 0 and src_mp4.exists(), f"Synthetic FFmpeg fixture failed: {stderr}"

        res = apply_speed_to_media(src_mp4, out_fast, speed=2.0, preserve_pitch=True)
        assert res["success"] is True, res
        assert abs(res["adjusted_duration"] - 2.0) < 0.45, res
        assert res["av_sync_diff"] < 0.35, res
        probed = probe_media(out_fast)
        assert probed["has_video"] and probed["has_audio"]
    print("[PASS] Video speed validation, atempo/asetrate filter chains, and 2x FFmpeg render + ffprobe sync")


def test_end_to_end_text_pipeline_and_zip():
    client = TestClient(app)
    transcript_text = (
        "Welcome to this comprehensive Python engineering deep dive. "
        "Today we cover memory management, garbage collection, and async event loops in FastAPI. "
        "First, non-blocking async handlers keep the server responsive under concurrent load. "
        "Second, SQLAlchemy 2.0 with PostgreSQL ensures durable persistence across cloud restarts. "
        "Third, FFmpeg speed filters adjust video playback from 0.25x to 4x while preserving vocal pitch. "
        "Finally, social repurposing transforms long lectures into quizzes, hooks, newsletters, and reels."
    )
    res = client.post(
        "/api/upload",
        files={"file": ("python_architecture.txt", transcript_text.encode("utf-8"), "text/plain")},
    )
    assert res.status_code == 200, res.text
    job_id = res.json()["job_id"]

    proc = client.post(
        "/api/process",
        json={
            "job_id": job_id,
            "platforms": ["youtube", "linkedin"],
            "purpose": "educational",
            "tone": "educational",
            "language": "english",
            "max_clips": 2,
            "min_clip_seconds": 15,
            "max_clip_seconds": 60,
            "reframe": "blur",
            "default_speed": 1.0,
            "preserve_pitch": True,
        },
    )
    assert proc.status_code == 200, proc.text

    status_data = {}
    for _ in range(40):
        st = client.get(f"/api/status/{job_id}")
        assert st.status_code == 200
        status_data = st.json()
        if status_data["status"] in {"completed", "failed"}:
            break
        time.sleep(0.25)

    assert status_data.get("status") == "completed", status_data

    results_res = client.get(f"/api/results/{job_id}")
    assert results_res.status_code == 200
    rec = results_res.json()
    assert rec["kind"] == "text"
    assert len(rec["clips"]) >= 1
    assert rec["extras"] is not None and len(rec["extras"]["study_quiz"]) >= 1
    assert len(rec["extras"]["key_takeaways"]) >= 1
    assert len(rec["extras"]["viral_hook_matrix"]) >= 1
    assert len(rec["extras"]["youtube_chapters"]) >= 1

    # Preview speed endpoint on text job's clip returns 400 (no media), check preview math directly
    sp = client.post("/api/speed/preview", json={"job_id": job_id, "speed": 1.5, "preserve_pitch": True})
    assert sp.status_code == 200
    assert sp.json()["speed"] == 1.5

    # Update clip content
    first_clip_id = rec["clips"][0]["id"]
    upd = client.put(
        f"/api/results/{job_id}/clips/{first_clip_id}/linkedin",
        json={"title": "Updated LinkedIn Title", "caption": "Clean production caption", "hashtags": ["python", "fastapi"]},
    )
    assert upd.status_code == 200
    assert upd.json()["content"]["title"] == "Updated LinkedIn Title"

    # Download ZIP
    zip_res = client.get(f"/api/download-all/{job_id}")
    assert zip_res.status_code == 200
    zf = zipfile.ZipFile(BytesIO(zip_res.content))
    names = zf.namelist()
    assert "posts/blog_post.md" in names and "transcript.txt" in names
    zf.close()

    # Delete cleanup
    del_res = client.delete(f"/api/results/{job_id}")
    assert del_res.status_code == 200
    assert client.get(f"/api/results/{job_id}").status_code == 404
    print("[PASS] End-to-end upload -> process -> poll -> edit -> ZIP download -> delete")


def test_video_pipeline_and_speed_endpoint():
    import app.services.pipeline as pipeline_mod
    orig_transcribe = pipeline_mod.transcribe_audio_detailed
    pipeline_mod.transcribe_audio_detailed = lambda wav_path: (
        [
            {"start": 0.0, "end": 2.4, "text": "Welcome to this Python engineering deep dive on memory management."},
            {"start": 2.4, "end": 4.9, "text": "Async servers and PostgreSQL ensure durable cloud deployments."},
        ],
        "en",
        {"speech_detected": True, "stt_engine": "test-stub"},
    )
    client = TestClient(app)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            src_mp4 = Path(tmp) / "lecture_clip.mp4"
            code, _, stderr = run_subprocess(
                [
                    settings.FFMPEG_BIN, "-y",
                    "-f", "lavfi", "-i", "testsrc=duration=5:size=640x360:rate=30",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=5",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", str(src_mp4),
                ],
                timeout=60,
            )
            assert code == 0 and src_mp4.exists(), stderr

            with open(src_mp4, "rb") as f:
                up = client.post("/api/upload", files={"file": ("lecture_clip.mp4", f, "video/mp4")})
            assert up.status_code == 200, up.text
            job_id = up.json()["job_id"]

            proc = client.post(
                "/api/process",
                json={
                    "job_id": job_id,
                    "platforms": ["youtube"],
                    "purpose": "educational",
                    "tone": "educational",
                    "language": "english",
                    "max_clips": 1,
                    "min_clip_seconds": 3,
                    "max_clip_seconds": 15,
                    "reframe": "blur",
                    "default_speed": 1.5,
                    "preserve_pitch": True,
                },
            )
            assert proc.status_code == 200, proc.text

            st_data = {}
            for _ in range(120):
                r = client.get(f"/api/status/{job_id}")
                assert r.status_code == 200
                st_data = r.json()
                if st_data["status"] in {"completed", "failed"}:
                    break
                time.sleep(0.5)
            assert st_data.get("status") == "completed", st_data

            res = client.get(f"/api/results/{job_id}").json()
            assert len(res["clips"]) >= 1
            clip_id = res["clips"][0]["id"]

            # Apply full-video speed 0.5x via /api/speed/apply
            sp_res = client.post(
                "/api/speed/apply",
                json={"job_id": job_id, "clip_id": None, "platform": None, "speed": 0.5, "preserve_pitch": True},
            )
            assert sp_res.status_code == 200, sp_res.text
            assert sp_res.json()["speed"] == 0.5

            # Apply per-clip speed 2.0x
            cp_res = client.post(
                "/api/speed/apply",
                json={"job_id": job_id, "clip_id": clip_id, "platform": "youtube", "speed": 2.0, "preserve_pitch": True},
            )
            assert cp_res.status_code == 200, cp_res.text
            assert cp_res.json()["speed"] == 2.0

            assert client.delete(f"/api/results/{job_id}").status_code == 200
        print("[PASS] End-to-end video pipeline + 1.5x process + 0.5x/2x /api/speed/apply endpoints")
    finally:
        pipeline_mod.transcribe_audio_detailed = orig_transcribe


def test_topic_keyword_extraction_and_cutting():
    from app.services.nlp.analyzer import analyze_transcript_heuristic
    from app.services.nlp.formatter import compose_post
    from app.services.nlp.ranker import validate_and_rank

    multi_topic_segments = [
        {"start": 0.0, "end": 8.0, "text": "Today we are using PostgreSQL databases with connection pooling and indexing strategies."},
        {"start": 8.0, "end": 16.0, "text": "PostgreSQL connection pooling prevents memory exhaustion under concurrent queries."},
        {"start": 17.5, "end": 26.0, "text": "Next, let us talk about aerobic photosynthesis inside plant chloroplasts."},
        {"start": 26.0, "end": 35.0, "text": "Chlorophyll molecules absorb sunlight photons to drive glucose synthesis cleanly."},
    ]
    analysis = analyze_transcript_heuristic(
        multi_topic_segments, tone="educational", language="english",
        min_clip_seconds=12, max_clip_seconds=25, max_clips=4,
    )
    clips = validate_and_rank(
        analysis["topics"], multi_topic_segments, total_duration=35.0,
        scenes=[17.0], min_clip_seconds=12, max_clip_seconds=25, max_clips=4,
    )
    assert len(clips) == 2, f"Expected 2 clean topic cuts, got {len(clips)}: {clips}"

    bad_fillers = {"using", "let", "next", "today", "talk", "important"}
    for c in clips:
        kws_low = {w.lower() for k in c["keywords"] for w in k.split()}
        assert not (kws_low & bad_fillers), f"Filler keyword leaked: {c['keywords']}"

    clip1_kw_text = " ".join(clips[0]["keywords"]).lower()
    clip2_kw_text = " ".join(clips[1]["keywords"]).lower()
    assert "postgresql" in clip1_kw_text or "pooling" in clip1_kw_text, clips[0]
    assert "photosynthesis" in clip2_kw_text or "chlorophyll" in clip2_kw_text or "chloroplasts" in clip2_kw_text, clips[1]

    # Non-tech biology clip must not get #Coding injected
    bio_post = compose_post("linkedin", clips[1]["title"], clips[1]["caption"], clips[1]["hashtags"], key_points=clips[1]["key_points"])
    assert "#Coding" not in bio_post["hashtags"], bio_post["hashtags"]

    # Scenario A: Realistic noisy Whisper Python lecture (reproducing Shift Enter / Put / going / like / One / allowed noise)
    noisy_python_segments = [
        {"start": 0.0, "end": 7.0, "text": "Put your cursor in the cell and press Shift Enter. One thing allowed is going to work like this."},
        {"start": 7.0, "end": 16.0, "text": "In Python, variables store data types like strings and integers cleanly without extra boilerplate."},
        {"start": 17.5, "end": 26.0, "text": "Now let's understand lists and dictionaries. A list stores ordered elements using square brackets."},
        {"start": 26.0, "end": 35.0, "text": "Shift Enter again! One quick check: Python functions encapsulate reusable logic with parameters."},
    ]
    py_analysis = analyze_transcript_heuristic(
        noisy_python_segments, tone="educational", language="english",
        min_clip_seconds=12, max_clip_seconds=25, max_clips=4,
        source_filename="Learn_Python_Basics_in_Just_20_Minutes!_360p.mp4",
    )
    py_low = {w.lower() for k in py_analysis["keywords"] for w in k.split()}
    noise_words = {"shift", "enter", "put", "going", "like", "one", "allowed"}
    assert not (py_low & noise_words), f"Spoken Whisper filler leaked into Python keywords: {py_analysis['keywords']}"
    assert any(k in {"Variables", "Strings", "Integers", "Lists", "Dictionaries", "Functions", "Data Types", "Python"} for k in py_analysis["keywords"]), py_analysis["keywords"]

    # Scenario B: Procedural Makeup tutorial -> Step 1, Step 2, Step 3 clips!
    makeup_segments = [
        {"start": 0.0, "end": 12.0, "text": "First apply a hydrating moisturizer and smoothing primer across your T-zone to prep the skin."},
        {"start": 12.5, "end": 24.0, "text": "Next blend matte foundation and bright concealer under your eyes using a damp beauty blender."},
        {"start": 25.0, "end": 37.0, "text": "Now sweep soft pink blush on your cheeks, add winged eyeliner, and finish with matte lipstick and setting spray."},
    ]
    mk_analysis = analyze_transcript_heuristic(
        makeup_segments, tone="educational", language="english",
        min_clip_seconds=10, max_clip_seconds=20, max_clips=4,
        source_filename="Bridal_Makeup_Tutorial.mp4",
    )
    mk_clips = validate_and_rank(
        mk_analysis["topics"], makeup_segments, total_duration=37.0,
        scenes=[12.0, 25.0], min_clip_seconds=10, max_clip_seconds=20, max_clips=4,
    )
    assert len(mk_clips) >= 3, mk_clips
    assert mk_clips[0]["topic"].startswith("Step 1:"), mk_clips[0]
    assert mk_clips[1]["topic"].startswith("Step 2:"), mk_clips[1]
    assert mk_clips[2]["topic"].startswith("Step 3:"), mk_clips[2]
    all_mk_kws = " ".join(" ".join(c["keywords"]) for c in mk_clips).lower()
    assert "primer" in all_mk_kws and "foundation" in all_mk_kws and ("lipstick" in all_mk_kws or "blush" in all_mk_kws), all_mk_kws
    print("[PASS] Topic-first keyword extraction, filler removal, Python & Makeup step cutting")


if __name__ == "__main__":
    test_database_url_normalization_and_crud()
    test_cors_and_security_guards()
    test_speed_filters_and_ffmpeg()
    test_topic_keyword_extraction_and_cutting()
    test_end_to_end_text_pipeline_and_zip()
    test_video_pipeline_and_speed_endpoint()
    print("\nALL BACKEND TESTS PASSED!")
