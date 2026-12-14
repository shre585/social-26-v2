# Social-26 v2 — One Upload. Every Platform.

**Social-26 v2** is a cleanly separated full-stack content repurposing platform built for real-world cloud deployment. It converts long-form videos, audio lectures, PDFs, DOCX files, markdown notes, or YouTube URLs into topic-aligned short clips, quizzes, cheat sheets, viral hooks, newsletters, and platform-tailored social posts.

## Architecture (Strictly Separated)

```
social-26-v2/
├── backend/          # Standalone FastAPI + SQLAlchemy + FFmpeg + Whisper API service
│   ├── app/          # Config, Database ORM, Repositories, NLP/Media Services, Routes
│   ├── tests/        # Automated API, DB, CORS, SSRF & FFmpeg speed test suite
│   ├── Dockerfile    # Independent Docker build context for Render / cloud hosts
│   └── README.md
├── frontend/         # Standalone React 18 + Vite 5 SPA
│   ├── src/          # Components, Pages (Home, Results, Dashboard), API client
│   ├── nginx.conf    # Production SPA routing & caching config
│   ├── Dockerfile    # Multi-stage Node -> Nginx build
│   └── README.md
├── docker-compose.yml # Local PostgreSQL 16 + Backend + Frontend orchestration
├── render.yaml        # Zero-config Render Blueprint (DB + Backend + Frontend)
└── run_local.bat      # Windows one-click dev launcher
```

## Quick Start (Local Development)

### Option 1: Native Dev (SQLite + Local Node)
1. Install backend dependencies:
   ```bash
   cd backend
   pip install -r requirements.txt
   ```
2. Install frontend dependencies:
   ```bash
   cd frontend
   npm install
   ```
3. Double-click `run_local.bat` on Windows (or start `uvicorn app.main:app --reload` in `backend/` and `npm run dev` in `frontend/`).

### Option 2: Docker Compose (PostgreSQL 16 + Backend + Frontend)
```bash
GEMINI_API_KEY=your_key_here docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API & Swagger Docs: `http://localhost:8000/docs`

## Deploying to Render (Free Tier)

1. Push this repository to GitHub (`main` branch).
2. In Render Dashboard, choose **New + -> Blueprint** and connect your GitHub repository.
3. Render reads `render.yaml` and automatically provisions:
   - `social-26-v2-db` (Free PostgreSQL)
   - `social-26-v2-backend` (Docker Web Service with automatic `DATABASE_URL` wiring)
   - `social-26-v2-frontend` (Static Site with SPA rewrites and `VITE_API_URL`)
4. **Add your AI API Key:** In Render -> `social-26-v2-backend` -> **Environment**, paste your `GEMINI_API_KEY` (prompted during Blueprint setup because `sync: false` keeps secrets out of Git).
5. If your Render backend receives a different URL slug, update `VITE_API_URL` on `social-26-v2-frontend` (and redeploy frontend) plus `CORS_ORIGINS` on `social-26-v2-backend` to match the exact frontend origin.
