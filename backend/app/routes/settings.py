import os
import re
import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from app.config import BACKEND_ROOT, settings

router = APIRouter(prefix="/api/settings", tags=["settings"])


class KeyUpdateRequest(BaseModel):
    provider: str
    api_key: str


def _mask_key(k: str) -> str:
    return f"{k[:6]}...{k[-4:]}" if k and len(k) >= 8 else ""


def _update_env(key: str, val: str) -> None:
    env_path = BACKEND_ROOT / ".env"
    if not env_path.exists():
        env_path.write_text(f"{key}={val}\n", encoding="utf-8")
        return
    txt = env_path.read_text(encoding="utf-8")
    pat = rf"^{re.escape(key)}=.*$"
    new_txt = re.sub(pat, f"{key}={val}", txt, flags=re.MULTILINE) if re.search(pat, txt, flags=re.MULTILINE) else txt.rstrip() + f"\n{key}={val}\n"
    env_path.write_text(new_txt, encoding="utf-8")


@router.get("")
async def get_settings():
    return {
        "ai_enabled": settings.is_ai_enabled,
        "active_provider": settings.active_llm_provider,
        "providers": {
            "gemini": {"name": "Google Gemini", "configured": bool(settings.GEMINI_API_KEY), "masked_key": _mask_key(settings.GEMINI_API_KEY), "model": settings.GEMINI_MODEL},
            "openai": {"name": "OpenAI", "configured": bool(settings.OPENAI_API_KEY), "masked_key": _mask_key(settings.OPENAI_API_KEY), "model": settings.OPENAI_MODEL},
            "anthropic": {"name": "Anthropic Claude", "configured": bool(settings.ANTHROPIC_API_KEY), "masked_key": _mask_key(settings.ANTHROPIC_API_KEY), "model": settings.ANTHROPIC_MODEL},
        },
    }


@router.post("/keys")
async def save_api_key(req: KeyUpdateRequest):
    if settings.ENVIRONMENT == "production" and not settings.ALLOW_RUNTIME_KEY_MUTATION:
        raise HTTPException(status_code=403, detail="Runtime API key mutation is disabled in production.")
    prov = req.provider.strip().lower()
    raw = req.api_key.strip()
    if not raw:
        raise HTTPException(status_code=400, detail="API key cannot be empty.")

    async with httpx.AsyncClient(timeout=15.0) as client:
        if prov == "gemini":
            r = await client.get("https://generativelanguage.googleapis.com/v1beta/models", headers={"x-goog-api-key": raw})
            if r.status_code != 200:
                raise HTTPException(status_code=400, detail="Invalid Gemini API key.")
            settings.GEMINI_API_KEY = raw
            os.environ["GEMINI_API_KEY"] = raw
            _update_env("GEMINI_API_KEY", raw)
            _update_env("LLM_PROVIDER", "gemini")
        elif prov == "openai":
            r = await client.get("https://api.openai.com/v1/models", headers={"Authorization": f"Bearer {raw}"})
            if r.status_code != 200:
                raise HTTPException(status_code=400, detail="Invalid OpenAI API key.")
            settings.OPENAI_API_KEY = raw
            os.environ["OPENAI_API_KEY"] = raw
            _update_env("OPENAI_API_KEY", raw)
            _update_env("LLM_PROVIDER", "openai")
        elif prov == "anthropic":
            if not raw.startswith("sk-ant-"):
                raise HTTPException(status_code=400, detail="Anthropic key must start with 'sk-ant-'.")
            settings.ANTHROPIC_API_KEY = raw
            os.environ["ANTHROPIC_API_KEY"] = raw
            _update_env("ANTHROPIC_API_KEY", raw)
            _update_env("LLM_PROVIDER", "anthropic")
        else:
            raise HTTPException(status_code=400, detail=f"Unsupported provider: {prov}")
    return {"success": True, "provider": prov, "active_provider": settings.active_llm_provider}


@router.delete("/keys/{provider}")
async def remove_api_key(provider: str):
    if settings.ENVIRONMENT == "production" and not settings.ALLOW_RUNTIME_KEY_MUTATION:
        raise HTTPException(status_code=403, detail="Runtime API key mutation is disabled in production.")
    prov = provider.strip().lower()
    env_map = {"gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}
    if prov not in env_map:
        raise HTTPException(status_code=400, detail="Unknown provider")
    setattr(settings, env_map[prov], "")
    os.environ[env_map[prov]] = ""
    _update_env(env_map[prov], "")
    return {"success": True, "active_provider": settings.active_llm_provider}
