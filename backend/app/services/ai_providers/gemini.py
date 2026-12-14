import hashlib
import time
from typing import List, Tuple
import httpx
from app.config import settings
from app.services.ai_providers.base import BaseAIProvider, ProviderError, raise_for_http_error

_MODEL_CACHE: dict[str, Tuple[float, List[str]]] = {}
_CACHE_TTL_SECONDS = 300.0


class GeminiProvider(BaseAIProvider):
    name = "gemini"

    def is_configured(self) -> bool:
        return bool(settings.GEMINI_API_KEY)

    def get_selected_model(self) -> str:
        return settings.GEMINI_MODEL or "gemini-3.5-flash-lite"

    def _headers(self) -> dict[str, str]:
        return {
            "Content-Type": "application/json",
            "x-goog-api-key": settings.GEMINI_API_KEY,
        }

    async def list_available_models(self, timeout: float = 10.0) -> List[str]:
        if not self.is_configured():
            return []
        key_hash = hashlib.sha256(settings.GEMINI_API_KEY.encode("utf-8")).hexdigest()[:16]
        cached = _MODEL_CACHE.get(key_hash)
        now = time.time()
        if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
            return cached[1]

        url = "https://generativelanguage.googleapis.com/v1beta/models"
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.get(url, headers={"x-goog-api-key": settings.GEMINI_API_KEY})
            if resp.status_code in {401, 403}:
                raise ProviderError("Gemini API key is invalid.", error_type="auth_error", status_code=resp.status_code, retryable=False)
            if resp.status_code != 200:
                return []
            models = [
                m["name"].replace("models/", "")
                for m in resp.json().get("models", [])
                if "generateContent" in m.get("supportedGenerationMethods", [])
            ]
            _MODEL_CACHE[key_hash] = (now, models)
            return models

    def _pick_fallback_model(self, available: List[str]) -> str:
        for candidate in ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.6-flash", "gemini-flash-latest"):
            if candidate in available:
                return candidate
        flash = [m for m in available if "flash" in m and "tts" not in m and "image" not in m]
        return flash[0] if flash else available[0]

    async def _raw_request(self, prompt: str, system_prompt: str, model: str, timeout: float) -> str:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": 8192, "temperature": 0.25},
        }
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, json=payload, headers=self._headers())

        if resp.status_code == 200:
            candidates = resp.json().get("candidates", [])
            if not candidates:
                raise ProviderError("Gemini returned no candidates.", error_type="empty_response", retryable=True)
            parts = candidates[0].get("content", {}).get("parts", [])
            if not parts:
                raise ProviderError("Gemini returned empty parts.", error_type="empty_response", retryable=True)
            return parts[0].get("text", "")

        raise_for_http_error("Gemini", resp)
        return ""
