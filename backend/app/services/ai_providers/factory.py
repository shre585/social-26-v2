from typing import Any, Dict, Optional
from app.config import settings
from app.services.ai_providers.anthropic import AnthropicProvider
from app.services.ai_providers.base import BaseAIProvider
from app.services.ai_providers.gemini import GeminiProvider
from app.services.ai_providers.openai import OpenAIProvider

_PROVIDERS: Dict[str, BaseAIProvider] = {
    "gemini": GeminiProvider(),
    "openai": OpenAIProvider(),
    "anthropic": AnthropicProvider(),
}


def get_ai_provider(provider_name: Optional[str] = None) -> Optional[BaseAIProvider]:
    target = (provider_name or settings.active_llm_provider or "mock").strip().lower()
    if target == "mock":
        return None
    adapter = _PROVIDERS.get(target)
    if adapter and adapter.is_configured():
        return adapter
    return None


async def get_ai_status(verify_live: bool = False) -> Dict[str, Any]:
    active = settings.active_llm_provider
    providers_status: Dict[str, Any] = {}
    for key, adapter in _PROVIDERS.items():
        configured = adapter.is_configured()
        selected_model = adapter.get_selected_model()
        info: Dict[str, Any] = {
            "configured": configured,
            "selected_model": selected_model,
            "model_verified": False,
            "available_models_count": 0,
            "note": "Configured" if configured else "Not configured",
        }
        if configured and verify_live:
            checked = await adapter.check_model_availability(timeout=8.0)
            info.update({
                "selected_model": checked.get("selected_model", selected_model),
                "model_verified": checked.get("model_verified", False),
                "available_models_count": checked.get("available_models_count", 0),
                "note": checked.get("note", "Configured"),
            })
        providers_status[key] = info

    active_info = providers_status.get(active, {})
    return {
        "ai_enabled": settings.is_ai_enabled,
        "active_provider": active,
        "active_model": active_info.get("selected_model") if active != "mock" else None,
        "model_verified": active_info.get("model_verified", False),
        "mode": "ai" if settings.is_ai_enabled else "heuristic_fallback",
        "warning": None if settings.is_ai_enabled else "No AI API key configured. Running in local heuristic fallback mode.",
        "providers": providers_status,
    }
