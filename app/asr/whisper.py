"""用 OpenAI Whisper 兼容接口做语音转写。

任何兼容 ``/audio/transcriptions`` 的服务都行（OpenAI 官方、本地 whisper.cpp 的
server、第三方代理等），改 ``OPENAI_BASE_URL`` 即可。
"""

from __future__ import annotations

from typing import Any

import httpx

from ..config import Settings
from ..extractors.base import ExtractError

# 单文件上限，避免误传超大文件（Whisper 官方限制约 25MB）。
_MAX_BYTES = 25 * 1024 * 1024


async def _download(client: httpx.AsyncClient, url: str, headers: dict[str, str]) -> bytes:
    try:
        resp = await client.get(url, headers=headers, follow_redirects=True)
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise ExtractError(f"下载媒体文件失败：{exc}", status=502) from exc
    if len(resp.content) > _MAX_BYTES:
        raise ExtractError(
            f"媒体文件 {len(resp.content) // 1024 // 1024}MB 超过 25MB 上限，"
            "建议先抽取音轨或分段转写。",
            status=413,
        )
    return resp.content


async def transcribe_media_url(
    client: httpx.AsyncClient,
    settings: Settings,
    media_url: str,
    *,
    filename: str = "audio.mp4",
    download_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """下载 media_url 并转写，返回 {text, language, segments}。"""
    if not settings.asr_enabled or not settings.openai_api_key:
        raise ExtractError(
            "该视频没有可用字幕，且未配置 ASR。请设置 ASR_ENABLED=1 与 OPENAI_API_KEY 后重试。",
            status=409,
        )

    audio = await _download(client, media_url, download_headers or {})

    url = settings.openai_base_url.rstrip("/") + "/audio/transcriptions"
    try:
        resp = await client.post(
            url,
            headers={"Authorization": f"Bearer {settings.openai_api_key}"},
            data={"model": settings.whisper_model, "response_format": "verbose_json"},
            files={"file": (filename, audio)},
            timeout=300.0,
        )
        resp.raise_for_status()
        body = resp.json()
    except httpx.HTTPError as exc:
        raise ExtractError(f"调用 ASR 接口失败：{exc}", status=502) from exc

    segments = [
        {"start": s.get("start"), "end": s.get("end"), "text": (s.get("text") or "").strip()}
        for s in body.get("segments", [])
    ]
    return {
        "text": body.get("text", "").strip(),
        "language": body.get("language", ""),
        "segments": segments,
    }
