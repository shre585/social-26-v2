import hashlib
import time
from typing import List, Tuple
import httpx
from app.config import settings
from app.services.ai_providers.base import BaseAIProvider, ProviderError, raise_for_http_error

_MODEL_CACHE: dict[str, Tuple[float, List[str]]] = {}
_CACHE_TTL_SECONDS = 300.0


class OpenAIProvider(BaseAIProvider):
    name = "openai"

    def is_configured(self) -> bool:
        return bool(settings.OPENAI_API_KEY)

    def get_selected_model(self) -> str:
        return settings.OPENAI_MODEL or "gpt-4o-mini"

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {settings.OPENAI_API_KEY}", "Content-Type": "application/json"}

    async def list_available_models(self, timeout: float = 10.0) -> List[str]:
        if not self.is_configured():
            return []
        key_hash = hashlib.sha256(settings.OPENAI_API_KEY.encode("utf-8")).hexdigest()[:16]
        cached = _MODEL_CACHE.get(key_hash)
        now = time.time()
        if cached and (now - cached[0]) < _CACHE_TTL_SECONDS:
            return cached[1]

        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.get("https://api.openai.com/v1/models", headers=self._headers())
            if resp.status_code in {401, 403}:
                raise ProviderError("OpenAI API key is invalid.", error_type="auth_error", status_code=resp.status_code, retryable=False)
            if resp.status_code != 200:
                return []
            models = [m["id"] for m in resp.json().get("data", []) if "id" in m]
            _MODEL_CACHE[key_hash] = (now, models)
            return models

    def _pick_fallback_model(self, available: List[str]) -> str:
        for candidate in ("gpt-4o-mini", "gpt-4.1-mini", "gpt-4o", "gpt-4-turbo"):
            if candidate in available:
                return candidate
        gpt4 = [m for m in available if m.startswith("gpt-4")]
        return gpt4[0] if gpt4 else available[0]

    async def _raw_request(self, prompt: str, system_prompt: str, model: str, timeout: float) -> str:
        payload = {
            "model": model,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}],
            "temperature": 0.25,
        }
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post("https://api.openai.com/v1/chat/completions", json=payload, headers=self._headers())

        if resp.status_code == 200:
            choices = resp.json().get("choices", [])
            if not choices:
                raise ProviderError("OpenAI returned no choices.", error_type="empty_response", retryable=True)
            return choices[0].get("message", {}).get("content", "")

        raise_for_http_error("OpenAI", resp)
        return ""
