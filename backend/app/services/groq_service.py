import json
import logging
import time
from functools import lru_cache
from typing import Any
from groq import APIConnectionError, APIStatusError, APITimeoutError, AuthenticationError, Groq, RateLimitError
from ..config import settings

logger = logging.getLogger("resolveai.ai")

class GroqServiceError(Exception):
    status_code = 503
    retry_after: int | None = None
    public_message = "The AI service is temporarily unavailable. Please retry shortly."

class GroqConfigurationError(GroqServiceError):
    public_message = "AI support is not configured. Please contact the support team."

class GroqUnavailableError(GroqServiceError):
    pass

class GroqRateLimitError(GroqServiceError):
    status_code = 429
    public_message = "The AI service is busy. Please retry shortly."

class GroqTimeoutError(GroqServiceError):
    status_code = 504
    public_message = "The AI service timed out. Your message was saved; please retry."

class GroqInvalidResponseError(GroqServiceError):
    status_code = 502
    public_message = "The AI service returned an unusable response. Please retry."

class GroqService:
    def __init__(self, client: Any = None, model: str | None = None):
        self.model = model or settings.groq_model
        if client is None:
            if not settings.groq_api_key:
                raise GroqConfigurationError("GROQ_API_KEY is not set")
            client = Groq(api_key=settings.groq_api_key, timeout=settings.groq_timeout_seconds, max_retries=1)
        self.client = client

    def complete_json(self, operation: str, system_prompt: str, user_prompt: str, schema: dict, max_tokens: int = 1200) -> dict:
        started = time.monotonic()
        logger.info("AI request started operation=%s model=%s", operation, self.model)
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
                response_format={"type": "json_schema", "json_schema": {"name": operation.replace("-", "_"), "strict": True, "schema": schema}},
                temperature=0.2,
                max_completion_tokens=max_tokens,
            )
            raw = response.choices[0].message.content
            if not raw:
                raise GroqInvalidResponseError("Groq returned an empty response")
            try:
                parsed = json.loads(raw)
                if not isinstance(parsed, dict):
                    raise ValueError("Expected a JSON object")
            except (json.JSONDecodeError, ValueError, TypeError) as exc:
                raise GroqInvalidResponseError("Groq returned invalid JSON") from exc
            logger.info("AI request completed operation=%s elapsed_ms=%d", operation, int((time.monotonic()-started)*1000))
            return parsed
        except GroqServiceError:
            raise
        except RateLimitError as exc:
            retry_after = exc.response.headers.get("retry-after")
            try: retry_seconds = max(1, int(float(retry_after))) if retry_after else None
            except (ValueError, TypeError): retry_seconds = None
            error = GroqRateLimitError("Groq rate limit reached")
            error.retry_after = retry_seconds
            logger.warning("AI request rate limited operation=%s", operation)
            raise error from exc
        except APITimeoutError as exc:
            logger.warning("AI request timed out operation=%s", operation)
            raise GroqTimeoutError("Groq request timed out") from exc
        except AuthenticationError as exc:
            logger.error("AI provider authentication failed operation=%s", operation)
            raise GroqConfigurationError("Groq rejected the configured API key") from exc
        except APIConnectionError as exc:
            logger.warning("AI provider connection failed operation=%s error=%s", operation, type(exc).__name__)
            raise GroqUnavailableError("Groq connection failed") from exc
        except APIStatusError as exc:
            logger.warning("AI provider error operation=%s status=%s", operation, exc.status_code)
            raise GroqUnavailableError(f"Groq returned HTTP {exc.status_code}") from exc

@lru_cache(maxsize=1)
def get_groq_service() -> GroqService:
    return GroqService()
