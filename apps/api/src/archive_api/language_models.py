"""One small interface for every model that writes, so nothing else cares which one is used.

A model gets text and returns text. It has no tools, no access to the database and no memory
between requests.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Protocol

import anthropic
import httpx

from .settings import Settings, get_settings

log = logging.getLogger("archive.models")
_TIMEOUT = 600
# USD per million tokens (input, output), from the public price list. Others show no cost.
_PRICES = {
    "claude-fable-5-2": (8.0, 40.0),
    "claude-opus-5-6": (4.0, 20.0),
    "claude-opus-5-5": (4.0, 20.0),
    "claude-sonnet-5-6": (2.0, 10.0),
    "claude-sonnet-5-5": (2.0, 10.0),
}


class ModelError(Exception):
    """Safe to show to people."""


@dataclass(slots=True)
class Usage:
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def cost_usd(self) -> float | None:
        prices = _PRICES.get(self.model)
        if prices is None:
            return None
        return round((self.input_tokens * prices[0] + self.output_tokens * prices[1]) / 1e6, 6)


class LanguageModel(Protocol):
    name: str

    def stream(
        self, system: str, prompt: str, schema: dict[str, Any], usage: Usage, limit: int = 4000
    ) -> Iterator[str]:
        """Pieces of a JSON document that follows the schema. Fills `usage` at the end."""
        ...


class Claude:
    def __init__(self, settings: Settings) -> None:
        self.name = settings.ai_model or "claude-opus-5-6"
        self.client = anthropic.Anthropic(
            api_key=settings.ai_key.get_secret_value(), timeout=_TIMEOUT,
            base_url=settings.ai_url or None,
        )  # fmt: skip

    def stream(
        self, system: str, prompt: str, schema: dict[str, Any], usage: Usage, limit: int = 4000
    ) -> Iterator[str]:
        try:
            with self.client.beta.messages.stream(
                model=self.name,
                max_tokens=limit + 12_000,  # thinking counts too
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_config={
                    "effort": "medium",
                    "format": {"type": "json_schema", "schema": _without_limits(schema)},
                },
                # A document can trip a safety classifier by its subject. The API then uses
                # another model, and `usage.model` says which.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            ) as stream:
                yield from stream.text_stream
                message = stream.get_final_message()
        except anthropic.AuthenticationError as error:
            raise ModelError("Anthropic rejected the key in ARCHIVE_AI_KEY.") from error
        except anthropic.NotFoundError as error:
            raise ModelError(f"Anthropic does not know the model {self.name}.") from error
        except anthropic.RateLimitError as error:
            raise ModelError("Anthropic is limiting requests. Try again in a moment.") from error
        except anthropic.APIStatusError as error:
            log.warning("anthropic error", extra={"status": error.status_code})
            raise ModelError(f"Anthropic answered with error {error.status_code}.") from error
        except anthropic.APIConnectionError as error:
            raise ModelError("Anthropic could not be reached.") from error
        usage.model = message.model
        usage.input_tokens += message.usage.input_tokens
        usage.output_tokens += message.usage.output_tokens
        if message.stop_reason != "end_turn":
            raise ModelError(_STOPS.get(str(message.stop_reason), "The model stopped early."))


def _without_limits(schema: Any) -> Any:
    """Claude refuses a schema with a largest number of items, and does not need one."""
    if isinstance(schema, dict):
        return {k: _without_limits(v) for k, v in schema.items() if k != "maxItems"}
    return schema


_STOPS = {
    "refusal": "The model declined to answer from these passages.",
    "max_tokens": "The answer was cut off because it was too long.",
    "schema_enforcement_failed": "The answer had the wrong format. Try again.",
}


class Compatible:
    """Any server with the OpenAI chat format, such as Ollama. The operator chooses the address."""

    def __init__(self, settings: Settings) -> None:
        self.name, self.temperature = settings.ai_model, settings.ai_temperature
        self.url = settings.ai_url.rstrip("/") + "/chat/completions"
        key = settings.ai_key.get_secret_value()
        self.client = httpx.Client(
            timeout=httpx.Timeout(_TIMEOUT, connect=10),
            headers={"authorization": f"Bearer {key}"} if key else {},
        )

    def stream(
        self, system: str, prompt: str, schema: dict[str, Any], usage: Usage, limit: int = 4000
    ) -> Iterator[str]:
        body: dict[str, Any] = {
            "model": self.name,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
            "stream": True,
            "stream_options": {"include_usage": True},
            "max_tokens": limit,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "answer", "strict": True, "schema": schema},
            },
        }
        if self.temperature is not None:
            body["temperature"] = self.temperature
        reason = None
        usage.model = self.name
        try:
            with self.client.stream("POST", self.url, json=body) as reply:
                if reply.status_code != 200:
                    reply.read()
                    log.warning("model server error", extra={"status": reply.status_code})
                    raise ModelError(
                        f"The model server answered with error {reply.status_code}. "
                        f"Check that the model {self.name} is installed there."
                    )
                for line in reply.iter_lines():
                    if not line.startswith("data:") or line[5:].strip() == "[DONE]":
                        continue
                    event = json.loads(line[5:])
                    if "error" in event:
                        raise ModelError("The model server stopped with an error.")
                    if counted := event.get("usage"):
                        usage.input_tokens += int(counted.get("prompt_tokens") or 0)
                        usage.output_tokens += int(counted.get("completion_tokens") or 0)
                    for choice in event.get("choices") or []:
                        reason = choice.get("finish_reason") or reason
                        if text := (choice.get("delta") or {}).get("content"):
                            yield text
        except httpx.HTTPError as error:
            raise ModelError("The model server could not be reached.") from error
        except (AttributeError, KeyError, TypeError, ValueError) as error:
            raise ModelError("The model server sent an answer that is not valid.") from error
        if reason == "length":
            raise ModelError(_STOPS["max_tokens"])


@lru_cache(maxsize=1)
def get_model() -> LanguageModel | None:
    """Nothing when no provider is set. Everything except answers still works."""
    settings = get_settings()
    if settings.ai_provider == "anthropic":
        return Claude(settings)
    if settings.ai_provider == "openai":
        return Compatible(settings)
    return None


def ask(
    model: LanguageModel, system: str, prompt: str, schema: dict[str, Any], usage: Usage,
    limit: int = 4000,
) -> dict[str, Any]:  # fmt: skip
    """The whole answer at once."""
    text = "".join(model.stream(system, prompt, schema, usage, limit))
    return parse(text)


def parse(text: str) -> dict[str, Any]:
    try:
        value = json.loads(text)
    except ValueError as error:
        raise ModelError(_STOPS["schema_enforcement_failed"]) from error
    if not isinstance(value, dict):
        raise ModelError(_STOPS["schema_enforcement_failed"])
    return value
