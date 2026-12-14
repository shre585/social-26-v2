@echo off
title Social-26 v2 Local Dev Launcher
echo ==================================================
echo   Starting Social-26 v2 Backend (FastAPI :8000)
echo ==================================================
start "Social-26 Backend" cmd /k "cd /d %~dp0backend && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload"

echo ==================================================
echo   Starting Social-26 v2 Frontend (Vite :5173)
echo ==================================================
start "Social-26 Frontend" cmd /k "cd /d %~dp0frontend && npm.cmd run dev"

echo.
echo Both services are starting in separate windows:
echo   Backend API Docs: http://localhost:8000/docs
echo   Frontend App:     http://localhost:5173
pause
