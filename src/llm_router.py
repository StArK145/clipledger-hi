"""Free-only LLM router with >=65s per-model Groq cooldown, reasoning tag stripping, and 300s timeout."""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional, Type, TypeVar

import litellm
from pydantic import BaseModel

from src.config import Settings, get_settings

T = TypeVar("T", bound=BaseModel)

USER_AGENT = "ClipLedger-HI/1.0 (+https://github.com/clipledger-hi)"
REASONING_TAG_RE = re.compile(
    r"<(?:think|thinking|reasoning|reflection)>.*?</(?:think|thinking|reasoning|reflection)>",
    flags=re.DOTALL | re.IGNORECASE,
)


def strip_reasoning_tags(text: str) -> str:
    """Remove <think>...</think> or leaked reasoning tags before saving or rendering copy."""
    cleaned = REASONING_TAG_RE.sub("", text)
    # Also strip any unclosed trailing <think> block if truncated
    cleaned = re.sub(r"<(?:think|thinking|reasoning|reflection)>.*$", "", cleaned, flags=re.DOTALL | re.IGNORECASE)
    return cleaned.strip()


def validate_free_model_id(model_id: str) -> None:
    """Guardrail: reject non-free OpenRouter IDs or unapproved paid models."""
    if model_id.startswith("openrouter/") and not (
        model_id.endswith(":free") or model_id == "openrouter/free"
    ):
        raise ValueError(f"Paid OpenRouter model blocked by $0/month guardrail: {model_id}")


@dataclass
class LLMCallResult:
    content: str
    model_used: str
    provider: str
    input_tokens: int
    output_tokens: int


class GroqCooldownTracker:
    """Tracks per-model last call timestamps to enforce >=65s cooldown before retrying same Groq model."""

    def __init__(
        self,
        cooldown_sec: float = 65.0,
        clock: Callable[[], float] = time.monotonic,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self.cooldown_sec = cooldown_sec
        self._clock = clock
        self._sleeper = sleeper
        self._last_call: dict[str, float] = {}

    def wait_if_needed(self, model_id: str) -> float:
        if not model_id.startswith("groq/"):
            return 0.0
        last = self._last_call.get(model_id)
        if last is None:
            return 0.0
        elapsed = self._clock() - last
        remaining = self.cooldown_sec - elapsed
        if remaining > 0:
            self._sleeper(remaining)
            return remaining
        return 0.0

    def record_call(self, model_id: str) -> None:
        if model_id.startswith("groq/"):
            self._last_call[model_id] = self._clock()


class FreeLLMRouter:
    """Routes role-based LLM calls strictly across $0/month providers."""

    def __init__(
        self,
        settings: Settings | None = None,
        cooldown_tracker: GroqCooldownTracker | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        guardrails = self.settings.models_cfg.get("guardrails", {})
        if guardrails.get("allow_paid_fallbacks", False):
            raise ValueError("allow_paid_fallbacks must remain false.")
        cooldown_sec = float(guardrails.get("groq_same_model_cooldown_sec", 65))
        self.timeout_sec = float(guardrails.get("llm_idle_timeout_sec", 300))
        self.cooldown = cooldown_tracker or GroqCooldownTracker(cooldown_sec=cooldown_sec)

    def _sync_env_keys(self) -> None:
        if self.settings.groq_api_key:
            os.environ["GROQ_API_KEY"] = self.settings.groq_api_key
        if self.settings.gemini_api_key:
            os.environ["GEMINI_API_KEY"] = self.settings.gemini_api_key
        if self.settings.openrouter_api_key:
            os.environ["OPENROUTER_API_KEY"] = self.settings.openrouter_api_key

    def _models_for_role(self, role: str) -> list[str]:
        roles = self.settings.models_cfg.get("roles", {})
        if role not in roles:
            raise KeyError(f"Unknown LLM role: {role}")
        cfg = roles[role]
        models = [cfg["primary"], *cfg.get("fallbacks", [])]
        for m in models:
            validate_free_model_id(m)
        return models

    def complete(
        self,
        role: str,
        messages: list[dict[str, str]],
        response_model: Optional[Type[T]] = None,
        temperature: float = 0.2,
    ) -> LLMCallResult:
        self._sync_env_keys()
        candidates = self._models_for_role(role)
        last_err: Exception | None = None

        for model_id in candidates:
            try:
                self.cooldown.wait_if_needed(model_id)
                kwargs: dict[str, Any] = {
                    "model": model_id,
                    "messages": messages,
                    "temperature": temperature,
                    "timeout": self.timeout_sec,
                    "extra_headers": {"User-Agent": USER_AGENT},
                }
                if model_id.startswith("groq/"):
                    kwargs["reasoning_format"] = "hidden"

                if response_model is not None:
                    schema = response_model.model_json_schema()
                    kwargs["response_format"] = {
                        "type": "json_schema",
                        "json_schema": {
                            "name": response_model.__name__,
                            "strict": True,
                            "schema": schema,
                        },
                    }

                self.cooldown.record_call(model_id)
                resp = litellm.completion(**kwargs)
                raw_text = resp.choices[0].message.content or ""
                cleaned = strip_reasoning_tags(raw_text)
                if not cleaned:
                    raise RuntimeError(f"Model {model_id} returned empty content.")

                if response_model is not None:
                    parsed = json.loads(cleaned)
                    response_model.model_validate(parsed)

                usage = getattr(resp, "usage", None)
                in_tok = int(getattr(usage, "prompt_tokens", 0) or 0)
                out_tok = int(getattr(usage, "completion_tokens", 0) or 0)
                provider = model_id.split("/", 1)[0]

                return LLMCallResult(
                    content=cleaned,
                    model_used=model_id,
                    provider=provider,
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                )
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                continue

        raise RuntimeError(f"All free-tier models failed for role '{role}': {last_err}") from last_err
