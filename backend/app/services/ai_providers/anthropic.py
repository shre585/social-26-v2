import hashlib
import time
from typing import List, Tuple
import httpx
from app.config import settings
from app.services.ai_providers.base import BaseAIProvider, ProviderError, raise_for_http_error

_MODEL_CACHE: dict[str, Tuple[float, List[str]]] = {}
_CACHE_TTL_SECONDS = 300.0


class AnthropicProvider(BaseAIProvider):
    name = "anthropic"

    def is_configured(self) -> bool:
        return bool(settings.ANTHROPIC_API_KEY)

    def get_selected_model(self) -> str:
        return settings.ANTHROPIC_MODEL or "claude-3-5-sonnet-20241022"

    def _headers(self) -> dict[str, str]:
        return {
            "x-api-key": settings.ANTHROPIC_API_KEY,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }

    async def list_available_models(self, timeout: float = 10.0) -> List[str]:
        if not self.is_configured():
            return []
        key_hash = hashlib.sha256(settings.ANTHROPIC_API_KEY.encode("utf-8")).hexdigest()[:16]
        cached = _MODEL_CACHE.get(key_hash)
        now = time.time()
        if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
            return cached[1]

        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.get("https://api.anthropic.com/v1/models", headers=self._headers())
            if resp.status_code in {401, 403}:
                raise ProviderError("Anthropic API key is invalid.", error_type="auth_error", status_code=resp.status_code, retryable=False)
            if resp.status_code != 200:
                return []
            models = [m["id"] for m in resp.json().get("data", []) if "id" in m]
            _MODEL_CACHE[key_hash] = (now, models)
            return models

    def _pick_fallback_model(self, available: List[str]) -> str:
        for candidate in ("claude-3-7-sonnet-latest", "claude-3-5-sonnet-20241022", "claude-3-5-haiku-20241022"):
            if candidate in available:
                return candidate
        claude = [m for m in available if "claude" in m]
        return claude[0] if claude else available[0]

    async def _raw_request(self, prompt: str, system_prompt: str, model: str, timeout: float) -> str:
        payload = {
            "model": model,
            "system": system_prompt,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 8192,
            "temperature": 0.25,
        }
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post("https://api.anthropic.com/v1/messages", json=payload, headers=self._headers())

        if resp.status_code == 200:
            parts = resp.json().get("content", [])
            if not parts:
                raise ProviderError("Anthropic returned empty content.", error_type="empty_response", retryable=True)
            return parts[0].get("text", "")

        raise_for_http_error("Anthropic", resp)
        return ""
