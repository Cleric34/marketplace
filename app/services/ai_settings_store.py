"""Runtime AI configuration store (BYOK).

Evaluators can set provider, model, and API key from the frontend/admin UI
without editing source code or .env files. Keys are kept in memory + optional
local json file under project root (gitignored).
"""

from __future__ import annotations

import json
import threading
from copy import deepcopy
from pathlib import Path
from typing import Any, Optional

from app.config import PROJECT_ROOT

_LOCK = threading.RLock()
_SETTINGS_PATH = PROJECT_ROOT / "ai_runtime_settings.json"

# Default models disclosed in README
DEFAULT_SETTINGS: dict[str, Any] = {
    "provider": "openai",  # openai | gemini
    "model": "gpt-4o-mini",
    "api_key": "",
    "temperature": 0.2,
    "max_tokens": 900,
    "enabled": True,
}

SUPPORTED_PROVIDERS = {
    "openai": {
        "label": "OpenAI",
        "models": ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "gpt-4.1"],
        "default_model": "gpt-4o-mini",
    },
    "gemini": {
        "label": "Google Gemini",
        "models": ["gemini-1.5-flash", "gemini-1.5-pro", "gemini-2.0-flash"],
        "default_model": "gemini-1.5-flash",
    },
}

_state: dict[str, Any] = deepcopy(DEFAULT_SETTINGS)


def _load_from_disk() -> None:
    global _state
    if not _SETTINGS_PATH.exists():
        return
    try:
        data = json.loads(_SETTINGS_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            merged = deepcopy(DEFAULT_SETTINGS)
            merged.update({k: v for k, v in data.items() if k in DEFAULT_SETTINGS})
            _state = merged
    except Exception:
        # Ignore corrupt file; keep defaults
        pass


def _save_to_disk() -> None:
    try:
        payload = deepcopy(_state)
        _SETTINGS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    except Exception:
        # Non-fatal: memory settings still work for the running process
        pass


# Load once on import
_load_from_disk()


def get_settings() -> dict[str, Any]:
    with _LOCK:
        return deepcopy(_state)


def get_public_settings() -> dict[str, Any]:
    """Return settings safe for API responses (mask API key)."""
    with _LOCK:
        s = deepcopy(_state)
    key = s.get("api_key") or ""
    s["api_key_set"] = bool(key.strip())
    s["api_key_masked"] = ("*" * 8 + key[-4:]) if len(key) >= 4 else ("********" if key else "")
    s.pop("api_key", None)
    s["supported_providers"] = {
        k: {"label": v["label"], "models": v["models"], "default_model": v["default_model"]}
        for k, v in SUPPORTED_PROVIDERS.items()
    }
    return s


def update_settings(
    *,
    provider: Optional[str] = None,
    model: Optional[str] = None,
    api_key: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    enabled: Optional[bool] = None,
    clear_api_key: bool = False,
) -> dict[str, Any]:
    with _LOCK:
        if provider is not None:
            p = provider.lower().strip()
            if p not in SUPPORTED_PROVIDERS:
                raise ValueError(f"Unsupported provider '{provider}'. Use: {list(SUPPORTED_PROVIDERS)}")
            _state["provider"] = p
            # If model empty/invalid for new provider, set default
            if not model and _state.get("model") not in SUPPORTED_PROVIDERS[p]["models"]:
                _state["model"] = SUPPORTED_PROVIDERS[p]["default_model"]

        if model is not None and model.strip():
            _state["model"] = model.strip()

        if clear_api_key:
            _state["api_key"] = ""
        elif api_key is not None and api_key.strip():
            # Empty string means "leave unchanged" when not clear_api_key
            _state["api_key"] = api_key.strip()

        if temperature is not None:
            _state["temperature"] = max(0.0, min(1.5, float(temperature)))
        if max_tokens is not None:
            _state["max_tokens"] = max(128, min(4000, int(max_tokens)))
        if enabled is not None:
            _state["enabled"] = bool(enabled)

        _save_to_disk()
        return deepcopy(_state)


def require_configured() -> dict[str, Any]:
    s = get_settings()
    if not s.get("enabled", True):
        raise RuntimeError("AI is disabled in settings. Enable it in AI Settings.")
    if not (s.get("api_key") or "").strip():
        raise RuntimeError(
            "No AI API key configured. Open AI Settings in the UI and paste your own key (BYOK)."
        )
    if s.get("provider") not in SUPPORTED_PROVIDERS:
        raise RuntimeError("Invalid AI provider configured.")
    return s
