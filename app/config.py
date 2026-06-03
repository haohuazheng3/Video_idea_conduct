"""运行配置，全部走环境变量，方便部署。"""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # B 站登录态：从浏览器 Cookie 里复制 SESSDATA。拿「AI 字幕 / 需要登录的字幕」基本必须。
    bilibili_sessdata: str = ""

    # ASR 兜底（视频没有字幕时，下音频转写）。兼容 OpenAI Whisper 接口。
    asr_enabled: bool = False
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    whisper_model: str = "whisper-1"

    # HTTP 抓取
    request_timeout: float = 20.0
    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    )


def load_settings() -> Settings:
    return Settings(
        bilibili_sessdata=os.getenv("BILIBILI_SESSDATA", "").strip(),
        asr_enabled=os.getenv("ASR_ENABLED", "").lower() in {"1", "true", "yes"},
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip(),
        whisper_model=os.getenv("WHISPER_MODEL", "whisper-1").strip(),
    )
