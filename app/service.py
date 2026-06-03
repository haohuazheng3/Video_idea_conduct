"""调度：判断平台 → 取字幕 / ASR → 拼成文案。"""

from __future__ import annotations

import httpx

from .asr import transcribe_media_url
from .config import Settings
from .extractors import BilibiliExtractor, DouyinExtractor
from .extractors.base import ExtractError
from .models import ExtractRequest, ExtractResponse, TranscriptSegment


def detect_platform(url: str) -> str:
    low = url.lower()
    if "bilibili.com" in low or "b23.tv" in low or "bv" in low or low.startswith("av"):
        return "bilibili"
    if "douyin.com" in low:
        return "douyin"
    raise ExtractError(
        "认不出平台。请粘贴 Bilibili（含 BV 号）或抖音（douyin.com / v.douyin.com）的链接。"
    )


def _join(segments: list[dict]) -> str:
    return "\n".join(s["text"] for s in segments if s.get("text"))


async def extract(req: ExtractRequest, settings: Settings, client: httpx.AsyncClient) -> ExtractResponse:
    platform = detect_platform(req.url)
    warnings: list[str] = []

    if platform == "bilibili":
        bili = BilibiliExtractor(settings, client)
        meta = await bili.fetch_meta(req.url)
        title = meta["title"]
        if meta["part_title"] and meta["part_title"] != title:
            title = f"{title} - {meta['part_title']}"

        resp = ExtractResponse(
            platform=platform,
            video_id=meta["bvid"],
            title=title,
            author=meta["author"],
            duration=meta["duration"],
            url=f"https://www.bilibili.com/video/{meta['bvid']}",
            cover=meta["cover"],
        )

        if not req.prefer_asr:
            subs = await bili.fetch_subtitles(meta["aid"], meta["cid"])
            if subs:
                chosen = subs[0]
                body = await bili.fetch_subtitle_text(chosen["subtitle_url"])
                segs = [
                    {"start": b.get("from"), "end": b.get("to"), "text": (b.get("content") or "").strip()}
                    for b in body
                ]
                resp.source = "subtitle"
                resp.language = chosen.get("lan", "")
                resp.segments = [TranscriptSegment(**s) for s in segs]
                resp.text = _join(segs)
                return resp
            if not settings.bilibili_sessdata:
                warnings.append("没配置 SESSDATA，B 站大多数字幕（含 AI 字幕）拿不到，已尝试走 ASR。")
            else:
                warnings.append("该视频没有字幕，已尝试走 ASR 兜底。")

        # 没字幕 / 强制 ASR：B 站音轨抽取（dash playurl）暂未实现，明确提示。
        resp.warnings = warnings + [
            "B 站的 ASR 兜底需要先抽取 dash 音轨，当前版本未实现。"
            "请优先确保配置了 SESSDATA 以拿到字幕。"
        ]
        if not resp.text:
            raise ExtractError(
                "拿不到该 B 站视频的字幕。请检查：1) 是否配置了有效 SESSDATA；"
                "2) 该视频本身是否有字幕。",
                status=409,
            )
        return resp

    # 抖音
    dy = DouyinExtractor(settings, client)
    meta = await dy.fetch_meta(req.url)
    resp = ExtractResponse(
        platform=platform,
        video_id=meta["aweme_id"],
        title=meta["title"],
        author=meta["author"],
        duration=meta["duration"],
        url=f"https://www.douyin.com/video/{meta['aweme_id']}",
        cover=meta["cover"],
    )
    if not meta.get("title"):
        warnings.append("抖音元信息接口可能已失效，未取到标题/作者。")

    # 抖音没有字幕，文案只能 ASR
    if not meta.get("play_url"):
        raise ExtractError(
            "没拿到抖音视频的播放地址，无法转写。抖音接口风控较强，"
            "可换 www.douyin.com/video/数字 链接重试。",
            status=409,
        )
    asr = await transcribe_media_url(
        client, settings, meta["play_url"],
        filename=f"{meta['aweme_id']}.mp4",
        download_headers={"Referer": "https://www.douyin.com/", "User-Agent": settings.user_agent},
    )
    resp.source = "asr"
    resp.language = asr["language"]
    resp.segments = [TranscriptSegment(**s) for s in asr["segments"]]
    resp.text = asr["text"]
    resp.warnings = warnings
    return resp
