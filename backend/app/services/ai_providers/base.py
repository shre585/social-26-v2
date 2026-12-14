import asyncio
import json
import logging
import random
import re
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Type
import httpx
from pydantic import BaseModel, Field, ValidationError, field_validator

logger = logging.getLogger("repurposer.ai")


class AITopicCandidate(BaseModel):
    topic: str = Field(..., min_length=1)
    subtopic: str = Field(default="")
    start: float = Field(..., ge=0.0)
    end: float = Field(..., gt=0.0)
    title: str = Field(..., min_length=1)
    hook: str = Field(default="")
    caption: str = Field(default="")
    hashtags: List[str] = Field(default_factory=list)
    keywords: List[str] = Field(default_factory=list)
    key_points: List[str] = Field(default_factory=list)
    importance: float = Field(default=0.8, ge=0.0, le=1.0)
    reason: str = Field(default="")
    confidence: float = Field(default=0.85, ge=0.0, le=1.0)

    @field_validator("end")
    @classmethod
    def check_end_gt_start(cls, v: float, info) -> float:
        start = info.data.get("start", 0.0)
        if v <= start:
            raise ValueError("Clip end timestamp must be greater than start timestamp.")
        return v


class AITopicAnalysisResponse(BaseModel):
    summary: str = Field(default="")
    keywords: List[str] = Field(default_factory=list)
    topics: List[AITopicCandidate] = Field(default_factory=list)
    confidence_warning: Optional[str] = None


class ProviderError(Exception):
    """Normalized AI error without secret credentials."""

    def __init__(
        self,
        message: str,
        error_type: str = "api_error",
        status_code: Optional[int] = None,
        retryable: bool = False,
    ):
        super().__init__(message)
        self.message = message
        self.error_type = error_type
        self.status_code = status_code
        self.retryable = retryable


def sanitize_error_text(text: str) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"(key|token|api_key)=[^&\s\"']+", r"\1=[REDACTED]", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"Bearer\s+[A-Za-z0-9\-\._~\+\/]+=*", "Bearer [REDACTED]", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"sk-[A-Za-z0-9\-_]{10,}", "[REDACTED_KEY]", cleaned)
    cleaned = re.sub(r"(AIza|AQ\.)[0-9A-Za-z\-_]{16,}", "[REDACTED_KEY]", cleaned)
    return cleaned


def raise_for_http_error(provider_label: str, resp: httpx.Response) -> None:
    """Uniformly map non-200 provider HTTP responses into typed ProviderError instances."""
    if resp.status_code == 429:
        raise ProviderError(f"{provider_label} rate limit exceeded.", error_type="rate_limit", status_code=429, retryable=True)
    if resp.status_code in {500, 502, 503, 504, 529}:
        raise ProviderError(
            f"{provider_label} temporary server error (HTTP {resp.status_code}).",
            error_type="server_error",
            status_code=resp.status_code,
            retryable=True,
        )
    if resp.status_code in {401, 403}:
        raise ProviderError(
            f"{provider_label} authentication failed.",
            error_type="auth_error",
            status_code=resp.status_code,
            retryable=False,
        )

    detail = ""
    try:
        detail = resp.json().get("error", {}).get("message", "")
    except Exception:
        detail = resp.text[:200]
    raise ProviderError(
        f"{provider_label} API error (HTTP {resp.status_code}): {sanitize_error_text(detail)}",
        error_type="api_error",
        status_code=resp.status_code,
        retryable=False,
    )


def extract_json_from_text(text: str) -> Optional[Dict[str, Any]]:
    if not text or not isinstance(text, str):
        return None
    cleaned = text.strip()
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:]
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:]
    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]
    cleaned = cleaned.strip()

    first_brace = cleaned.find("{")
    last_brace = cleaned.rfind("}")
    if first_brace != -1 and last_brace > first_brace:
        try:
            parsed = json.loads(cleaned[first_brace : last_brace + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None


class BaseAIProvider(ABC):
    name: str = "base"

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    def get_selected_model(self) -> str:
        ...

    @abstractmethod
    async def list_available_models(self, timeout: float = 10.0) -> List[str]:
        ...

    def _pick_fallback_model(self, available: List[str]) -> str:
        return available[0] if available else self.get_selected_model()

    async def check_model_availability(self, timeout: float = 10.0) -> Dict[str, Any]:
        configured_model = self.get_selected_model()
        if not self.is_configured():
            return {
                "provider": self.name,
                "configured": False,
                "selected_model": configured_model,
                "model_verified": False,
                "available_models_count": 0,
                "note": "API key not configured",
            }
        try:
            available = await self.list_available_models(timeout=timeout)
            if not available:
                return {
                    "provider": self.name,
                    "configured": True,
                    "selected_model": configured_model,
                    "model_verified": False,
                    "available_models_count": 0,
                    "note": "Using configured model",
                }
            if configured_model in available:
                return {
                    "provider": self.name,
                    "configured": True,
                    "selected_model": configured_model,
                    "model_verified": True,
                    "available_models_count": len(available),
                    "note": f"Verified '{configured_model}'",
                }
            fb = self._pick_fallback_model(available)
            return {
                "provider": self.name,
                "configured": True,
                "selected_model": fb,
                "model_verified": True,
                "available_models_count": len(available),
                "note": f"Switched to available model '{fb}'",
            }
        except Exception as exc:
            return {
                "provider": self.name,
                "configured": True,
                "selected_model": configured_model,
                "model_verified": False,
                "available_models_count": 0,
                "note": sanitize_error_text(str(exc))[:120],
            }

    @abstractmethod
    async def _raw_request(self, prompt: str, system_prompt: str, model: str, timeout: float) -> str:
        ...

    async def generate_json(
        self,
        prompt: str,
        system_prompt: str,
        schema_model: Optional[Type[BaseModel]] = None,
        timeout: float = 25.0,
        max_retries: int = 2,
    ) -> Dict[str, Any]:
        if not self.is_configured():
            raise ProviderError(f"{self.name} API key is missing.", error_type="missing_key")

        model_info = await self.check_model_availability(timeout=min(10.0, timeout))
        model = model_info.get("selected_model") or self.get_selected_model()

        last_error: Optional[ProviderError] = None
        current_prompt = prompt

        for attempt in range(max_retries):
            try:
                raw_text = await self._raw_request(
                    prompt=current_prompt,
                    system_prompt=system_prompt,
                    model=model,
                    timeout=timeout,
                )
                parsed = extract_json_from_text(raw_text)
                if parsed is None:
                    last_error = ProviderError(f"{self.name} returned malformed JSON.", error_type="invalid_json", retryable=True)
                    current_prompt = prompt + "\n\nCRITICAL: Return ONLY valid JSON."
                elif schema_model is not None:
                    try:
                        return schema_model.model_validate(parsed).model_dump()
                    except ValidationError as ve:
                        last_error = ProviderError(
                            f"{self.name} schema error: {ve.errors()[0].get('msg', 'invalid schema')}",
                            error_type="validation_error",
                            retryable=True,
                        )
                        current_prompt = prompt + "\n\nCRITICAL: Strictly match the JSON schema."
                else:
                    return parsed
            except ProviderError as pe:
                last_error = pe
                if not pe.retryable:
                    raise
            except httpx.TimeoutException:
                last_error = ProviderError(f"{self.name} timed out after {timeout:.0f}s.", error_type="timeout", retryable=True)
            except httpx.RequestError as exc:
                last_error = ProviderError(f"{self.name} network error: {sanitize_error_text(str(exc))}", error_type="network_error", retryable=True)
            except Exception as exc:
                raise ProviderError(f"{self.name} error: {sanitize_error_text(str(exc))}", error_type="api_error", retryable=False)

            if attempt < max_retries - 1:
                if (
                    self.name == "gemini"
                    and last_error is not None
                    and last_error.error_type in {"timeout", "server_error", "rate_limit"}
                    and model != "gemini-3.5-flash-lite"
                ):
                    model = "gemini-3.5-flash-lite"
                await asyncio.sleep((1.0 * (2 ** attempt)) + random.uniform(0.0, 0.3))

        raise last_error or ProviderError(f"{self.name} failed after {max_retries} attempts.")
