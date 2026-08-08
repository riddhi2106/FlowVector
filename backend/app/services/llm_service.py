"""LLM client: Google AI Studio (Gemma) with optional Ollama fallback."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.core.config import settings

GOOGLE_API_BASE = "https://generativelanguage.googleapis.com/v1beta"

# Shared client avoids TLS handshake per call.
_http_client: httpx.AsyncClient | None = None


def _client() -> httpx.AsyncClient:
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(timeout=httpx.Timeout(45.0, connect=10.0))
    return _http_client


def is_google_llm_configured() -> bool:
    return bool(settings.google_api_key)


def active_llm_provider() -> str:
    if settings.llm_provider == "ollama":
        return "ollama"
    if settings.llm_provider == "google":
        return "google" if is_google_llm_configured() else "none"
    # auto
    return "google" if is_google_llm_configured() else "ollama"


def _parse_json_response(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    if not text:
        return None
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            try:
                parsed = json.loads(match.group())
                return parsed if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                return None
    return None


async def _google_generate(
    prompt: str,
    *,
    json_mode: bool = False,
    max_output_tokens: int = 2048,
) -> str | None:
    if not settings.google_api_key:
        return None

    url = f"{GOOGLE_API_BASE}/models/{settings.gemma_model}:generateContent"
    generation_config: dict[str, Any] = {
        "temperature": 0.1,
        "maxOutputTokens": max_output_tokens,
    }
    if json_mode:
        generation_config["responseMimeType"] = "application/json"

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": generation_config,
    }

    try:
        response = await _client().post(
            url,
            params={"key": settings.google_api_key},
            json=payload,
        )
        response.raise_for_status()
        body = response.json()
        candidates = body.get("candidates") or []
        if not candidates:
            return None
        parts = candidates[0].get("content", {}).get("parts") or []
        texts = [p.get("text", "") for p in parts if p.get("text")]
        return "".join(texts).strip() or None
    except (httpx.HTTPError, httpx.ConnectError, KeyError, IndexError):
        return None


async def _ollama_generate(
    prompt: str,
    *,
    json_mode: bool = False,
) -> str | None:
    request_json: dict[str, Any] = {
        "model": settings.ollama_model,
        "prompt": prompt,
        "stream": False,
        "options": {"num_predict": 2048},
    }
    if json_mode:
        request_json["format"] = "json"

    try:
        response = await _client().post(
            f"{settings.ollama_base_url}/api/generate",
            json=request_json,
        )
        response.raise_for_status()
        return response.json().get("response", "").strip() or None
    except (httpx.HTTPError, httpx.ConnectError):
        return None


async def generate_text(prompt: str, *, max_output_tokens: int = 512) -> str | None:
    provider = active_llm_provider()
    if provider == "google":
        text = await _google_generate(
            prompt, json_mode=False, max_output_tokens=max_output_tokens
        )
        if text:
            return text
        if settings.llm_provider != "google":
            return await _ollama_generate(prompt, json_mode=False)
        return None
    if provider == "ollama":
        return await _ollama_generate(prompt, json_mode=False)
    return None


async def generate_json(prompt: str) -> dict[str, Any] | None:
    provider = active_llm_provider()
    # Keep outputs small — structured extraction does not need long completions.
    max_tokens = 2048 if len(prompt) > 5000 else 1024

    if provider == "google":
        raw = await _google_generate(
            prompt, json_mode=True, max_output_tokens=max_tokens
        )
        if raw:
            parsed = _parse_json_response(raw)
            if parsed:
                return parsed
        # Only fall back to Ollama when provider is auto and Google failed.
        if settings.llm_provider != "google":
            raw = await _ollama_generate(prompt, json_mode=True)
            return _parse_json_response(raw) if raw else None
        return None

    if provider == "ollama":
        raw = await _ollama_generate(prompt, json_mode=True)
        return _parse_json_response(raw) if raw else None

    return None
