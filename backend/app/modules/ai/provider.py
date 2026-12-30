import json
import logging
from dataclasses import dataclass
from typing import Protocol

import httpx

from app.core.config import settings
from app.core.errors import AppError

logger = logging.getLogger("zenex.ai")


@dataclass
class AICompletion:
    content: str
    provider: str
    model: str


class AIUnconfiguredError(AppError):
    def __init__(self, message: str = "AI provider is not configured on this server. Set AI_API_KEY on the backend.") -> None:
        super().__init__(message, status_code=503, code="ai_provider_unconfigured")


class AIProviderError(AppError):
    def __init__(self, message: str = "AI provider request failed.") -> None:
        super().__init__(message, status_code=502, code="ai_provider_error")


class AIProvider(Protocol):
    name: str
    model: str

    def generate(
        self,
        messages: list[dict[str, str]],
        *,
        system_prompt: str,
        json_mode: bool = False,
    ) -> AICompletion: ...


class OpenAICompatibleProvider:
    """Modular adapter supporting OpenAI, Gemini OpenAI-compat, Groq, Ollama, etc."""

    def __init__(self, *, api_key: str | None, base_url: str, model: str, timeout: float) -> None:
        self.name = "openai_compatible"
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def generate(
        self,
        messages: list[dict[str, str]],
        *,
        system_prompt: str,
        json_mode: bool = False,
    ) -> AICompletion:
        if settings.ai_provider == "disabled" or not self.api_key:
            raise AIUnconfiguredError()

        payload: dict = {
            "model": self.model,
            "messages": [{"role": "system", "content": system_prompt}, *messages],
            "temperature": 0.4,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url}/chat/completions"

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as exc:
            logger.warning("AI provider timeout: %s", exc)
            raise AIProviderError("AI provider timed out. Please retry shortly.") from exc
        except httpx.HTTPError as exc:
            logger.warning("AI provider network failure: %s", exc)
            raise AIProviderError("Unable to reach the configured AI provider.") from exc

        if response.status_code >= 400:
            logger.warning("AI provider returned HTTP %d", response.status_code)
            raise AIProviderError(f"AI provider returned HTTP {response.status_code}.")

        try:
            data = response.json()
            content = str(data["choices"][0]["message"]["content"]).strip()
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise AIProviderError("AI provider returned an unexpected response format.") from exc

        return AICompletion(content=content, provider=self.name, model=self.model)


def get_ai_provider() -> AIProvider:
    """Factory returning the configured backend AI provider."""
    if settings.ai_provider == "disabled":
        raise AIUnconfiguredError("AI assistant is disabled on this server.")
    return OpenAICompatibleProvider(
        api_key=settings.ai_api_key,
        base_url=settings.ai_base_url,
        model=settings.ai_model,
        timeout=settings.ai_timeout_seconds,
    )


def parse_json_safely(raw_text: str) -> dict:
    """Extract JSON object from a model completion or wrap as structured text."""
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
        return {"items": parsed}
    except json.JSONDecodeError:
        return {"content": raw_text}
