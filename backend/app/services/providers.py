import asyncio
import random
from typing import Any

import httpx

from app.core.config import settings


class HostedInferenceError(RuntimeError):
    pass


async def hosted_post(url: str, token: str, payload: dict[str, Any], timeout: float = 60.0):
    if not token:
        raise HostedInferenceError("Hosted inference credentials are not configured")
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    last_error: Exception | None = None
    for attempt in range(4):
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(url, headers=headers, json=payload)
            if response.status_code == 429:
                await asyncio.sleep((2 ** attempt) + random.random())
                continue
            response.raise_for_status()
            return response.json()
        except httpx.HTTPError as exc:
            last_error = exc
            await asyncio.sleep((2 ** attempt) + random.random())
    raise HostedInferenceError(f"Hosted inference failed after retries: {last_error}")


async def hf_caption(image_url_or_bytes: bytes) -> str:
    if not settings.hf_token:
        raise HostedInferenceError("HF_TOKEN is required for BLIP image captioning")
    url = settings.blip_endpoint_url or f"https://router.huggingface.co/hf-inference/models/{settings.blip_model}"
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            url,
            headers={"Authorization": f"Bearer {settings.hf_token}", "Accept": "application/json"},
            content=image_url_or_bytes,
        )
    if response.status_code >= 400:
        raise HostedInferenceError(f"BLIP inference failed: {response.status_code}")
    data = response.json()
    if isinstance(data, list) and data:
        return str(data[0].get("generated_text", "")).strip()
    raise HostedInferenceError("Unexpected BLIP response format")


async def generate_story(prompt: str) -> str:
    prompt += """

    RESPONSE REQUIREMENTS:

    Generate the complete memory story in both
    English and Tamil.

    Format:

    ## English Story
    Generate a natural English story.

    ## தமிழ் நினைவுக் கதை
    Generate the same story in natural Tamil.

    Rules:
    - Maintain chronological order.
    - Use only the provided evidence.
    - Do not invent dates, people or locations.
    - Clearly indicate uncertain information.
    - Use meaningful Tamil, not Tanglish.
    """
    if settings.story_provider == "anthropic":
        if not settings.anthropic_api_key:
            raise HostedInferenceError("ANTHROPIC_API_KEY is required")
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": settings.anthropic_api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                json={"model": settings.story_model, "max_tokens": 1200, "messages": [{"role": "user", "content": prompt}]},
            )
        response.raise_for_status()
        data = response.json()
        return "".join(block.get("text", "") for block in data.get("content", [])).strip()

    if not settings.openrouter_api_key:
        raise HostedInferenceError("OPENROUTER_API_KEY is required")
    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(
            "https://openrouter.ai/api/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.openrouter_api_key}", "Content-Type": "application/json"},
            json={"model": settings.story_model, "messages": [{"role": "user", "content": prompt}]},
        )
    response.raise_for_status()
    data = response.json()
    choices = data.get("choices") or []
    if not choices:
        raise HostedInferenceError("Unexpected story API response")
    return str(choices[0]["message"]["content"]).strip()
