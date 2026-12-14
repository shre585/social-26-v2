import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from app.config import settings
from app.database import init_db
from app.routes import process, results, settings as settings_routes, speed, upload

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("repurposer")

init_db()

app = FastAPI(
    title="Social-26 v2 Repurposer API",
    description="Production multi-platform social & educational content repurposing engine.",
    version="2.0.0",
)

_allow_all = "*" in settings.CORS_ORIGINS and settings.ENVIRONMENT != "production"
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if _allow_all else settings.CORS_ORIGINS,
    allow_credentials=not _allow_all,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "Range", "If-Range"],
    expose_headers=["Content-Disposition", "Content-Range", "Accept-Ranges"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    headers = {}
    origin = (request.headers.get("origin") or "").rstrip("/")
    if origin and (_allow_all or origin in settings.CORS_ORIGINS):
        headers["Access-Control-Allow-Origin"] = "*" if _allow_all else origin
        headers["Vary"] = "Origin"
        if not _allow_all:
            headers["Access-Control-Allow-Credentials"] = "true"
    return JSONResponse(status_code=500, content={"detail": "Internal server error."}, headers=headers)


settings.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/files", StaticFiles(directory=str(settings.OUTPUT_DIR)), name="files")

app.include_router(upload.router)
app.include_router(process.router)
app.include_router(results.router)
app.include_router(speed.router)
app.include_router(settings_routes.router)


@app.get("/")
async def root():
    return {"app": "Social-26 v2 API", "version": "2.0.0", "docs": "/docs", "health": "/api/health"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
