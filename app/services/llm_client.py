"""Real LLM clients (OpenAI + Google Gemini) using BYOK API keys.

No mocked responses. If the provider call fails, we raise — callers surface the error.
"""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.services import ai_settings_store


class LLMError(Exception):
    pass


def _extract_json_object(text: str) -> dict[str, Any]:
    text = (text or "").strip()
    if not text:
        raise LLMError("Empty model response")

    # Direct JSON
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass

    # Fenced block
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    if m:
        try:
            data = json.loads(m.group(1))
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass

    # First {...} blob
    m = re.search(r"\{.*\}", text, re.S)
    if m:
        try:
            data = json.loads(m.group(0))
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass

    # Fallback envelope if model returned prose
    return {
        "insight": text[:2000],
        "confidence": 0.55,
        "recommended_actions": [],
        "metrics": {},
        "raw_text": True,
    }


def _normalize_insight(data: dict[str, Any], *, provider: str, model: str) -> dict[str, Any]:
    insight = str(data.get("insight") or data.get("summary") or data.get("analysis") or "").strip()
    if not insight:
        insight = "Model returned no insight field."

    actions = data.get("recommended_actions") or data.get("actions") or []
    if isinstance(actions, str):
        actions = [actions]
    if not isinstance(actions, list):
        actions = [str(actions)]
    actions = [str(a).strip() for a in actions if str(a).strip()][:12]

    try:
        confidence = float(data.get("confidence", 0.7))
    except (TypeError, ValueError):
        confidence = 0.7
    confidence = max(0.0, min(1.0, confidence))

    metrics = data.get("metrics") if isinstance(data.get("metrics"), dict) else {}

    return {
        "insight": insight,
        "confidence": confidence,
        "recommended_actions": actions,
        "metrics": metrics,
        "model": f"{provider}:{model}",
        "provider": provider,
        "llm": True,
    }


def call_openai(
    *,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2,
    max_tokens: int = 900,
    timeout: float = 60.0,
) -> str:
    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    body = {
        "model": model,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, headers=headers, json=body)
    except httpx.HTTPError as exc:
        raise LLMError(f"OpenAI network error: {exc}") from exc

    if resp.status_code >= 400:
        raise LLMError(f"OpenAI API error {resp.status_code}: {resp.text[:500]}")

    payload = resp.json()
    try:
        return payload["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError(f"Unexpected OpenAI response shape: {payload}") from exc


def call_gemini(
    *,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2,
    max_tokens: int = 900,
    timeout: float = 60.0,
) -> str:
    # Google Generative Language API (API key query param)
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    body = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, json=body)
    except httpx.HTTPError as exc:
        raise LLMError(f"Gemini network error: {exc}") from exc

    if resp.status_code >= 400:
        raise LLMError(f"Gemini API error {resp.status_code}: {resp.text[:500]}")

    payload = resp.json()
    try:
        parts = payload["candidates"][0]["content"]["parts"]
        texts = [p.get("text", "") for p in parts if isinstance(p, dict)]
        text = "\n".join(t for t in texts if t).strip()
        if not text:
            raise KeyError("empty text")
        return text
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError(f"Unexpected Gemini response shape: {payload}") from exc


def generate_structured_insight(
    *,
    task: str,
    context: dict[str, Any],
    question: str | None = None,
    settings: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Call the configured real LLM and return a normalized insight payload."""
    s = settings or ai_settings_store.require_configured()
    provider = s["provider"]
    model = s["model"]
    api_key = s["api_key"]
    temperature = float(s.get("temperature", 0.2))
    max_tokens = int(s.get("max_tokens", 900))

    system_prompt = (
        "You are SupplyNexus AI, an enterprise supply-chain analyst copilot. "
        "You MUST use only the provided marketplace context facts. "
        "Do not invent SKUs, warehouses, vendors, or order IDs that are not in the context. "
        "Return ONLY valid JSON with keys: "
        "insight (string), confidence (0-1 number), recommended_actions (string array), "
        "metrics (object with supporting numbers/lists). "
        "recommended_actions must be concrete operational next steps."
    )

    user_payload = {
        "task": task,
        "question": question,
        "context": context,
        "output_schema": {
            "insight": "string",
            "confidence": "number 0..1",
            "recommended_actions": ["string"],
            "metrics": {},
        },
    }
    user_prompt = (
        "Analyze the following SupplyNexus marketplace context and complete the task.\n"
        f"TASK: {task}\n"
        + (f"USER QUESTION: {question}\n" if question else "")
        + "CONTEXT JSON:\n"
        + json.dumps(user_payload["context"], default=str)[:14000]
        + "\n\nRespond with JSON only."
    )

    if provider == "openai":
        raw = call_openai(
            api_key=api_key,
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    elif provider == "gemini":
        raw = call_gemini(
            api_key=api_key,
            model=model,
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
        )
    else:
        raise LLMError(f"Unsupported provider: {provider}")

    parsed = _extract_json_object(raw)
    return _normalize_insight(parsed, provider=provider, model=model)


def test_connection(settings: dict[str, Any] | None = None) -> dict[str, Any]:
    """Lightweight live call to verify key/provider/model."""
    s = settings or ai_settings_store.require_configured()
    result = generate_structured_insight(
        task="connection_test",
        context={
            "message": "Reply with a short operational readiness insight confirming you can analyze supply-chain data.",
            "sample_kpi": {"orders": 1, "gmv": 1000},
        },
        question="Confirm AI connection with one recommended action.",
        settings=s,
    )
    return {
        "ok": True,
        "provider": s["provider"],
        "model": s["model"],
        "sample_insight": result.get("insight"),
        "llm": True,
    }
