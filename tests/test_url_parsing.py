"""链接解析与平台识别的单测（不联网）。"""

import asyncio

import pytest

from app.config import Settings
from app.extractors.base import ExtractError
from app.extractors.bilibili import BilibiliExtractor
from app.extractors.douyin import DouyinExtractor
from app.service import detect_platform

S = Settings()


def bili():
    return BilibiliExtractor(S, client=None)  # 解析方法不碰网络


def douyin():
    return DouyinExtractor(S, client=None)


# ---- Bilibili ----
@pytest.mark.parametrize("raw,expect", [
    ("https://www.bilibili.com/video/BV1SiDcB5ETs/", ("bvid", "BV1SiDcB5ETs")),
    ("BV1SiDcB5ETs", ("bvid", "BV1SiDcB5ETs")),
    ("https://www.bilibili.com/video/av170001", ("aid", "170001")),
    ("看看这个 https://www.bilibili.com/video/BV1fRSfBWE5X?p=3", ("bvid", "BV1fRSfBWE5X")),
])
def test_bili_parse_id(raw, expect):
    assert bili().parse_id(raw) == expect


def test_bili_parse_page():
    assert bili().parse_page("https://www.bilibili.com/video/BV1fRSfBWE5X?p=3") == 3
    assert bili().parse_page("https://www.bilibili.com/video/BV1fRSfBWE5X") == 1


def test_bili_parse_id_invalid():
    with pytest.raises(ExtractError):
        bili().parse_id("just some random text")


# ---- 抖音 ----
def test_douyin_pure_id():
    assert asyncio.run(douyin().resolve_id("7300000000000000000")) == "7300000000000000000"


def test_douyin_video_url():
    url = "https://www.douyin.com/video/7300000000000000000"
    assert asyncio.run(douyin().resolve_id(url)) == "7300000000000000000"


def test_douyin_modal_id():
    url = "https://www.douyin.com/discover?modal_id=7300000000000000000"
    assert asyncio.run(douyin().resolve_id(url)) == "7300000000000000000"


def test_douyin_invalid():
    with pytest.raises(ExtractError):
        asyncio.run(douyin().resolve_id("nope"))


# ---- 平台识别 ----
@pytest.mark.parametrize("url,platform", [
    ("https://www.bilibili.com/video/BV1SiDcB5ETs/", "bilibili"),
    ("BV1SiDcB5ETs", "bilibili"),
    ("https://b23.tv/abcd", "bilibili"),
    ("https://v.douyin.com/abcd/", "douyin"),
    ("https://www.douyin.com/video/73000", "douyin"),
])
def test_detect_platform(url, platform):
    assert detect_platform(url) == platform


def test_detect_platform_unknown():
    with pytest.raises(ExtractError):
        detect_platform("https://youtube.com/watch?v=x")
