from __future__ import annotations

import asyncio
import base64
import json
import logging
from pathlib import Path
from typing import Any

import httpx
from pydantic import ValidationError

from app.ai.admission import AIAdmissionGate
from app.ai.pricing import estimate_cost
from app.ai.prompts import PROMPT_VERSION, SYSTEM_PROMPT, build_user_prompt
from app.ai.schemas import GenerationResult, parse_generated_post
from app.config import Settings
from app.domain import AlbumContext, MediaItem

logger = logging.getLogger(__name__)


class AIProviderError(RuntimeError):
    pass


class DeepSeekProvider:
    name = "deepseek"

    def __init__(self, settings: Settings) -> None:
        self.model = settings.ai_model
        self.max_attempts = settings.ai_max_attempts
        self.input_price = settings.ai_input_price_per_million
        self.output_price = settings.ai_output_price_per_million
        self._admission = AIAdmissionGate(
            settings.ai_max_concurrency,
            settings.ai_max_queue,
            settings.ai_queue_timeout_seconds,
        )
        self._client = httpx.AsyncClient(
            base_url=settings.deepseek_base_url.rstrip("/"),
            headers={"Authorization": f"Bearer {settings.deepseek_api_key.get_secret_value()}"},
            timeout=httpx.Timeout(settings.ai_timeout_seconds),
            limits=httpx.Limits(max_connections=settings.ai_max_concurrency + 2),
        )

    async def generate_post(self, media: list[MediaItem], user_comment: str | None, context: AlbumContext, previous_caption: str | None = None) -> GenerationResult:
        prompt = build_user_prompt(
            comment=user_comment,
            child_name=context.child_name,
            child_age=context.child_age,
            humor_level=context.humor_level,
            emoji_enabled=context.emoji_enabled,
            caption_length=context.caption_length,
            custom_style=context.custom_style_prompt,
            previous_caption=previous_caption,
        )
        content: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
        for item in media:
            if item.local_path:
                content.append({"type": "image_url", "image_url": {"url": self._data_url(item.local_path, item.mime_type)}})

        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": content if len(content) > 1 else prompt}],
            "response_format": {"type": "json_object"},
            "max_tokens": 900,
            "thinking": {"type": "disabled"},
        }
        last_error: Exception | None = None
        async with self._admission.slot():
            for attempt in range(1, self.max_attempts + 1):
                raw: str | None = None
                try:
                    response = await self._client.post("/chat/completions", json=payload)
                    response.raise_for_status()
                    body = response.json()
                    raw = body["choices"][0]["message"]["content"]
                    post = parse_generated_post(raw)
                    usage = body.get("usage") or {}
                    input_tokens = usage.get("prompt_tokens")
                    output_tokens = usage.get("completion_tokens")
                    return GenerationResult(
                        post=post,
                        provider=self.name,
                        model=body.get("model", self.model),
                        prompt_version=PROMPT_VERSION,
                        raw_response={"id": body.get("id"), "model": body.get("model"), "finish_reason": body["choices"][0].get("finish_reason"), "content": json.loads(raw)},
                        input_tokens=input_tokens,
                        output_tokens=output_tokens,
                        estimated_cost=estimate_cost(
                            input_tokens,
                            output_tokens,
                            self.input_price,
                            self.output_price,
                        ),
                    )
                except (httpx.TimeoutException, httpx.NetworkError, httpx.HTTPStatusError, ValidationError, KeyError, TypeError, json.JSONDecodeError) as exc:
                    last_error = exc
                    retryable = not isinstance(exc, httpx.HTTPStatusError) or exc.response.status_code in {408, 409, 429, 500, 502, 503, 504}
                    if attempt >= self.max_attempts or not retryable:
                        break
                    if isinstance(exc, ValidationError | json.JSONDecodeError) and raw:
                        payload["messages"].extend(
                            [
                                {"role": "assistant", "content": raw},
                                {
                                    "role": "user",
                                    "content": (
                                        "Предыдущий JSON не прошёл схему. Исправь его и "
                                        "верни только полный валидный JSON."
                                    ),
                                },
                            ]
                        )
                    logger.warning("ai_generation_retry", extra={"provider": self.name, "model": self.model, "attempt": attempt, "error_type": type(exc).__name__})
                    await asyncio.sleep(min(2 ** (attempt - 1), 8))
        raise AIProviderError(f"DeepSeek generation failed: {type(last_error).__name__}") from last_error

    async def healthcheck(self) -> None:
        response = await self._client.get("/models")
        response.raise_for_status()
        models = {item["id"] for item in response.json().get("data", [])}
        if self.model not in models:
            raise AIProviderError(f"Configured model is unavailable: {self.model}")

    async def close(self) -> None:
        await self._client.aclose()

    @staticmethod
    def _data_url(path: Path, mime_type: str | None) -> str:
        mime = mime_type or "image/jpeg"
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{encoded}"
