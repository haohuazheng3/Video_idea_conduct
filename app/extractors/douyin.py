"""抖音文案提取（尽力而为）。

现实情况：抖音**没有公开字幕接口**，Web 详情接口还有 a_bogus 等签名 + 强风控。
所以这里的策略是：
1. 解析分享文案 / 短链（v.douyin.com）拿到 aweme_id。
2. 尽力调 iesdouyin 的 iteminfo 接口拿标题、作者、无水印播放地址。
3. 文案只能靠 **ASR**：把视频音轨转写。没开 ASR 就只返回元信息 + 提示。

抖音这条链路本身就脆，接口随时可能失效，失败时给出清晰提示，不假装成功。
"""

from __future__ import annotations

import re
from typing import Any

import httpx

from ..config import Settings
from .base import ExtractError

# 分享文案里常见：https://v.douyin.com/xxxxx/  或  www.douyin.com/video/123456
_SHORT_RE = re.compile(r"https?://v\.douyin\.com/[0-9A-Za-z_\-]+")
_VIDEO_ID_RE = re.compile(r"(?:/video/|modal_id=|/note/)(\d{10,25})")
_PURE_ID_RE = re.compile(r"^\d{10,25}$")

_API_ITEM = "https://www.iesdouyin.com/web/api/v2/aweme/iteminfo/"


class DouyinExtractor:
    platform = "douyin"

    def __init__(self, settings: Settings, client: httpx.AsyncClient):
        self.settings = settings
        self.client = client

    def _headers(self) -> dict[str, str]:
        return {
            "User-Agent": self.settings.user_agent,
            "Referer": "https://www.douyin.com/",
        }

    async def resolve_id(self, raw: str) -> str:
        raw = raw.strip()
        if _PURE_ID_RE.match(raw):
            return raw

        m = _VIDEO_ID_RE.search(raw)
        if m:
            return m.group(1)

        # 短链：跟随重定向，从落地 URL 里抠 id。
        short = _SHORT_RE.search(raw)
        if short:
            try:
                resp = await self.client.get(
                    short.group(0), headers=self._headers(), follow_redirects=True
                )
            except httpx.HTTPError as exc:
                raise ExtractError(f"展开抖音短链失败：{exc}", status=502) from exc
            final_url = str(resp.url)
            m = _VIDEO_ID_RE.search(final_url)
            if m:
                return m.group(1)
            raise ExtractError(
                "短链展开后没找到视频 id，抖音可能改了跳转规则。"
                "可以在浏览器打开后把地址栏里的 /video/数字 链接发我。"
            )

        raise ExtractError(
            "没认出抖音视频。支持：分享文案里的 v.douyin.com 短链、"
            "www.douyin.com/video/数字 链接，或纯数字 aweme_id。"
        )

    async def fetch_meta(self, raw_url: str) -> dict[str, Any]:
        aweme_id = await self.resolve_id(raw_url)
        meta: dict[str, Any] = {
            "aweme_id": aweme_id,
            "title": "",
            "author": "",
            "duration": None,
            "cover": "",
            "play_url": "",
        }
        # 尽力拿元信息；接口挂了不致命，靠 ASR 也能出文案。
        try:
            resp = await self.client.get(
                _API_ITEM, params={"item_ids": aweme_id}, headers=self._headers()
            )
            data = resp.json()
            items = data.get("item_list") or []
            if items:
                it = items[0]
                meta["title"] = it.get("desc", "")
                meta["author"] = it.get("author", {}).get("nickname", "")
                video = it.get("video", {})
                meta["duration"] = (video.get("duration") or 0) // 1000 or None
                cover_list = video.get("cover", {}).get("url_list") or []
                meta["cover"] = cover_list[0] if cover_list else ""
                play = video.get("play_addr", {}).get("url_list") or []
                # 去掉 playwm（水印）→ play 拿无水印
                meta["play_url"] = (play[0].replace("playwm", "play") if play else "")
        except (httpx.HTTPError, ValueError):
            # 静默：交由上层用 ASR 兜底或返回提示
            pass
        return meta
