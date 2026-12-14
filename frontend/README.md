# Social-26 v2 Frontend (React 18 + Vite 5)

Standalone Neo-Brutalist Coffee UI for **Social-26 v2**. Communicates strictly over HTTP/JSON with the decoupled FastAPI backend via `VITE_API_URL`.

## Features
- **General & Educational Modes:** Dedicated intelligence modes tailoring clip extraction, captions, hashtags, quizzes, cheat sheets, viral hook matrices, and newsletters.
- **Speed Studio (`0.25x – 4x`):** Ratio-compensated HTML5 playback preview, pitch preservation toggle (`atempo`), full-source rendering, per-clip/per-platform overrides, and batch speed application.
- **Platform Pack:** Instagram Reels, YouTube Shorts, YouTube Video, Facebook Reels, X (Twitter), Snapchat Spotlight, LinkedIn Post, and Carousel Decks.
- **Resilient Networking:** Pre-upload `/api/health` wake-up ping (prevents cold-start `ERR_CONNECTION_RESET`), upload progress tracking, and multi-retry job polling.

## Local Setup

```bash
cd frontend
npm install
npm run dev
```

During local Vite development, `/api` and `/files` automatically proxy to `http://127.0.0.1:8000`.

## Production Static Build

```bash
cd frontend
VITE_API_URL=https://your-backend.onrender.com npm run build
```

Deploy the resulting `dist/` folder to Render Static Site, Vercel, Netlify, or serve via the included `Dockerfile` (`nginx.conf`).
