"""Bilibili 文案提取。

流程：
1. 从链接 / 分享文案里解析出 BV 号（或 av 号）。
2. ``x/web-interface/view`` 拿视频元信息 + cid（分 P 取第一个，可指定 p）。
3. ``x/player/wbi/v2``（带 WBI 签名 + SESSDATA Cookie）拿字幕列表。
4. 下字幕 JSON，拼成整篇文案。
5. 没有字幕时，若开了 ASR，则下音频转写（交给上层调度）。

注意：
- 「AI 字幕」和大部分人工字幕都要登录态，所以 SESSDATA 基本必填。
- 本仓库的开发沙箱网络被白名单挡住，连不上 api.bilibili.com，需在开放网络的
  机器上运行；提取器对网络错误有清晰报错。
"""

from __future__ import annotations

import re
from typing import Any

import httpx

from ..config import Settings
from .base import ExtractError
from .wbi import enc_wbi, keys_from_nav

_API_NAV = "https://api.bilibili.com/x/web-interface/nav"
_API_VIEW = "https://api.bilibili.com/x/web-interface/view"
_API_PLAYER = "https://api.bilibili.com/x/player/wbi/v2"

# BV1xxxxxxxxx / av12345 都支持
_BV_RE = re.compile(r"(BV[0-9A-Za-z]{10})")
_AV_RE = re.compile(r"av(\d+)", re.IGNORECASE)
# 短链 b23.tv/xxxx
_B23_RE = re.compile(r"https?://b23\.tv/[0-9A-Za-z]+")
# 链接里的分 P，?p=2
_P_RE = re.compile(r"[?&]p=(\d+)")


class BilibiliExtractor:
    platform = "bilibili"

    def __init__(self, settings: Settings, client: httpx.AsyncClient):
        self.settings = settings
        self.client = client

    # ---- 链接解析 ----------------------------------------------------------
    @staticmethod
    def parse_page(raw: str) -> int:
        m = _P_RE.search(raw)
        return int(m.group(1)) if m else 1

    @staticmethod
    def parse_id(raw: str) -> tuple[str, str]:
        """返回 (id_type, id_value)；id_type 为 'bvid' 或 'aid'。"""
        raw = raw.strip()
        m = _BV_RE.search(raw)
        if m:
            return "bvid", m.group(1)
        m = _AV_RE.search(raw)
        if m:
            return "aid", m.group(1)
        raise ExtractError(
            "没从这段文字里认出 B 站视频。支持：含 BV 号的完整链接、av 号、"
            "或直接粘 BV 号。短链 b23.tv 请先在浏览器打开拿到真实链接。"
        )

    def _cookies(self) -> dict[str, str]:
        return {"SESSDATA": self.settings.bilibili_sessdata} if self.settings.bilibili_sessdata else {}

    def _headers(self) -> dict[str, str]:
        return {
            "User-Agent": self.settings.user_agent,
            "Referer": "https://www.bilibili.com/",
        }

    async def _get_json(self, url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            resp = await self.client.get(
                url, params=params, headers=self._headers(), cookies=self._cookies()
            )
            resp.raise_for_status()
            data = resp.json()
        except httpx.HTTPError as exc:  # 网络 / 状态码错误
            raise ExtractError(f"请求 B 站接口失败：{exc}", status=502) from exc
        if data.get("code") != 0:
            raise ExtractError(
                f"B 站接口返回错误 code={data.get('code')}：{data.get('message')}",
                status=502,
            )
        return data["data"]

    # ---- WBI 签名 key ------------------------------------------------------
    async def _wbi_keys(self) -> tuple[str, str]:
        # nav 接口未登录也能拿 wbi_img，但带 Cookie 更稳。
        try:
            resp = await self.client.get(
                _API_NAV, headers=self._headers(), cookies=self._cookies()
            )
            data = resp.json()
        except httpx.HTTPError as exc:
            raise ExtractError(f"请求 B 站 nav 接口失败：{exc}", status=502) from exc
        wbi = data.get("data", {}).get("wbi_img", {})
        if not wbi.get("img_url") or not wbi.get("sub_url"):
            raise ExtractError("拿不到 WBI 签名密钥（nav 接口异常）", status=502)
        return keys_from_nav(wbi["img_url"], wbi["sub_url"])

    # ---- 主流程 ------------------------------------------------------------
    async def fetch_meta(self, raw_url: str) -> dict[str, Any]:
        id_type, id_value = self.parse_id(raw_url)
        page = self.parse_page(raw_url)
        params = {id_type: id_value}
        info = await self._get_json(_API_VIEW, params)

        pages = info.get("pages") or []
        if page < 1 or page > max(len(pages), 1):
            page = 1
        cid = info["cid"]
        part_title = ""
        if pages:
            idx = min(page, len(pages)) - 1
            cid = pages[idx]["cid"]
            part_title = pages[idx].get("part", "")

        return {
            "aid": info["aid"],
            "bvid": info["bvid"],
            "cid": cid,
            "title": info.get("title", ""),
            "part_title": part_title,
            "author": info.get("owner", {}).get("name", ""),
            "duration": info.get("duration"),
            "cover": info.get("pic", ""),
        }

    async def fetch_subtitles(self, aid: int, cid: int) -> list[dict[str, Any]]:
        img_key, sub_key = await self._wbi_keys()
        params = enc_wbi({"aid": aid, "cid": cid}, img_key, sub_key)
        data = await self._get_json(_API_PLAYER, params)
        return data.get("subtitle", {}).get("subtitles", []) or []

    async def fetch_subtitle_text(self, subtitle_url: str) -> list[dict[str, Any]]:
        if subtitle_url.startswith("//"):
            subtitle_url = "https:" + subtitle_url
        try:
            resp = await self.client.get(subtitle_url, headers=self._headers())
            resp.raise_for_status()
            body = resp.json()
        except httpx.HTTPError as exc:
            raise ExtractError(f"下载字幕文件失败：{exc}", status=502) from exc
        return body.get("body", []) or []
