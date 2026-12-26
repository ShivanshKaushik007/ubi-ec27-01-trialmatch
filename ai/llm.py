"""Unified LLM client supporting local Ollama (default) + optional free-tier APIs.

Configuration via `.env` (no code changes needed to switch models):
- LLM_PROVIDER=ollama        -> local Ollama (`qwen2.5:7b` on RTX 3050 6GB, or `qwen2.5:3b` on 8GB RAM)
- LLM_PROVIDER=openai_compat -> any OpenAI-compatible free tier (Groq, OpenRouter, vLLM, etc.)
- LLM_PROVIDER=gemini        -> Google AI Studio Gemini REST API (optional free tier)
"""

from __future__ import annotations

import logging
import os

import httpx

logger = logging.getLogger(__name__)


class LLMClientError(RuntimeError):
    """Raised when the configured LLM provider is unreachable or returns an invalid payload."""


def generate_text(
    *,
    system_prompt: str,
    user_prompt: str,
    provider: str | None = None,
    model: str | None = None,
    temperature: float | None = None,
    timeout_seconds: int | None = None,
) -> tuple[str, str]:
    """Generate a text completion and return `(answer_text, model_label)`."""
    prov = (provider or os.getenv("LLM_PROVIDER", "ollama")).strip().lower()
    mdl = (model or os.getenv("LLM_MODEL", "qwen2.5:7b")).strip()
    temp = float(temperature if temperature is not None else os.getenv("LLM_TEMPERATURE", "0.1"))
    timeout = int(
        timeout_seconds if timeout_seconds is not None else os.getenv("LLM_TIMEOUT_SECONDS", "90")
    )

    if prov == "ollama":
        base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
        url = f"{base_url}/api/chat"
        payload = {
            "model": mdl,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "stream": False,
            "options": {"temperature": temp},
        }
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                data = resp.json()
            text = data.get("message", {}).get("content", "").strip()
            return text, f"ollama/{mdl}"
        except Exception as exc:
            raise LLMClientError(
                f"Ollama call failed at {url} (model={mdl}). Ensure Ollama is running and pulled: {exc}"
            ) from exc

    if prov == "openai_compat":
        api_key = os.getenv("LLM_API_KEY", "").strip()
        base_url = os.getenv("LLM_API_BASE_URL", "").rstrip("/")
        if not api_key or not base_url:
            raise LLMClientError(
                "LLM_API_KEY and LLM_API_BASE_URL must be set for openai_compat provider."
            )
        url = f"{base_url}/chat/completions"
        payload = {
            "model": mdl,
            "temperature": temp,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(
                    url, headers={"Authorization": f"Bearer {api_key}"}, json=payload
                )
                resp.raise_for_status()
                data = resp.json()
            text = data["choices"][0]["message"]["content"].strip()
            return text, f"openai_compat/{mdl}"
        except Exception as exc:
            raise LLMClientError(f"openai_compat LLM call failed: {exc}") from exc

    if prov == "gemini":
        api_key = os.getenv("LLM_API_KEY", "").strip()
        if not api_key:
            raise LLMClientError("LLM_API_KEY must be set for gemini provider.")
        gemini_model = mdl if "gemini" in mdl else "gemini-2.0-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{gemini_model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": temp},
        }
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(url, params={"key": api_key}, json=payload)
                resp.raise_for_status()
                data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            return text, f"gemini/{gemini_model}"
        except Exception as exc:
            raise LLMClientError(f"Gemini LLM call failed: {exc}") from exc

    raise LLMClientError(
        f"Unsupported LLM_PROVIDER='{prov}'. Use ollama, openai_compat, or gemini."
    )
