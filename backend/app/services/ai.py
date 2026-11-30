"""One place for calls to the Gemini API.

Uses a pinned model (an alias like "gemini-flash-latest" can silently move to a
model with different behavior or pricing). If the model is overloaded or out
of quota it retries once, then tries the fallback model. Callers still handle
failure: every AI feature in the app has a rule-based fallback.
"""
import asyncio

import structlog

from app.core.config import settings

log = structlog.get_logger()

# Errors worth retrying: overloaded (503), quota/rate limit (429), timeouts.
_RETRYABLE = ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "DEADLINE_EXCEEDED", "timed out")


def _retryable(exc: Exception) -> bool:
    return any(code in str(exc) for code in _RETRYABLE)


async def generate_json(prompt: str) -> str:
    """Text of a JSON-mode response. Raises the last error if every attempt fails."""
    if not settings.gemini_api_key:
        raise RuntimeError("Gemini API key not configured")
    from google import genai

    client = genai.Client(api_key=settings.gemini_api_key)
    attempts = [settings.gemini_model, settings.gemini_model]
    if settings.gemini_fallback_model and settings.gemini_fallback_model != settings.gemini_model:
        attempts.append(settings.gemini_fallback_model)
    last: Exception = RuntimeError("no attempt made")
    for i, model in enumerate(attempts):
        try:
            response = await client.aio.models.generate_content(
                model=model, contents=prompt, config={"response_mime_type": "application/json"}
            )
            return response.text or ""
        except Exception as e:  # SDK raises various error types
            last = e
            if not _retryable(e):
                raise
            log.warning("gemini_retry", model=model, attempt=i + 1, error=str(e)[:120])
            await asyncio.sleep(1.5 if i == 0 else 0)
    raise last
