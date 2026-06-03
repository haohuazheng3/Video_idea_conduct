"""请求 / 响应数据模型。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class ExtractRequest(BaseModel):
    url: str = Field(..., description="Bilibili 或抖音的视频链接 / 分享文案 / BV 号")
    prefer_asr: bool = Field(
        default=False,
        description="即使有字幕也强制走 ASR 转写（默认 False：优先用官方字幕）",
    )


class TranscriptSegment(BaseModel):
    start: float | None = Field(default=None, description="起始秒")
    end: float | None = Field(default=None, description="结束秒")
    text: str


class ExtractResponse(BaseModel):
    platform: str
    video_id: str
    title: str = ""
    author: str = ""
    duration: int | None = None
    url: str = ""
    cover: str = ""
    # 文案来源：subtitle（官方/AI字幕）| asr（语音转写）
    source: str = ""
    language: str = ""
    text: str = ""
    segments: list[TranscriptSegment] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
