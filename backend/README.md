# Social-26 v2 Backend (FastAPI + SQLAlchemy + FFmpeg + Whisper)

Standalone REST & media processing API for **Social-26 v2**. Designed to run independently of any frontend service, deployable via Python/Uvicorn or its standalone `Dockerfile`.

## Core Capabilities
- **Database Persistence (`SQLAlchemy 2.0`):** Automatically connects to PostgreSQL via `DATABASE_URL` (`postgresql+psycopg://`) in production, or falls back cleanly to local WAL-mode SQLite (`data/uploads/social26.db`).
- **Media & Document Ingestion:** Streaming multipart uploads (`POST /api/upload`), SSRF-guarded URL/YouTube ingestion via `yt-dlp` (`POST /api/upload-url`), PDF (`pypdf`), DOCX (`python-docx`), and TXT/MD extraction.
- **Speech Recognition:** `faster-whisper` (`tiny`/`base`) with VAD filtering and explicit memory cleanup (`gc.collect()`).
- **FFmpeg Engine (`0.25x – 4x`):** Pitch-preserved `atempo` / raw `asetrate` speed processing, quarter-resolution `boxblur` social reframing, audiograms, thumbnails, and speed-scaled `.srt` subtitles.
- **Security:** Strict explicit CORS policy (with CORS headers preserved on `500` responses), `403` production lock on runtime key mutations, strict 12-hex-character job ID validation, and safe path joining.

## Local Setup

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate | Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env to add GEMINI_API_KEY (optional - heuristic fallback works without a key)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Automated Verification

```bash
cd backend
python tests/test_api_and_db.py
```

## Production Docker Build

```bash
cd backend
docker build -t social-26-v2-backend .
docker run -p 8000:8000 -e ENVIRONMENT=production -e CORS_ORIGINS="https://your-frontend.onrender.com" -e DATABASE_URL="postgresql+psycopg://..." social-26-v2-backend
```
