"""Bilibili WBI 签名。

B 站从 2023 年起，对一批 Web 接口（含拿字幕的 ``x/player/wbi/v2``）要求带
WBI 签名参数 ``w_rid`` + ``wts``，否则返回 -403 / 风控。算法参考社区整理的
bilibili-API-collect 文档，这里用纯标准库实现，方便单测。
"""

from __future__ import annotations

import hashlib
import time
import urllib.parse
from typing import Any

# 固定的重排表（来自 B 站前端 JS，社区已逆向）。
MIXIN_KEY_ENC_TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
    33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40,
    61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11,
    36, 20, 34, 44, 52,
]

# urlencode 后还要再剔除的字符（B 站前端这么做）。
_FILTER_CHARS = "!'()*"


def get_mixin_key(orig: str) -> str:
    """把 img_key + sub_key 拼成的 64 位串按重排表打乱，取前 32 位。"""
    return "".join(orig[i] for i in MIXIN_KEY_ENC_TAB)[:32]


def enc_wbi(
    params: dict[str, Any],
    img_key: str,
    sub_key: str,
    *,
    wts: int | None = None,
) -> dict[str, Any]:
    """给 ``params`` 追加 ``wts`` 和 ``w_rid``，返回新字典。

    ``wts`` 可注入，方便测试；正常调用留空取当前时间。
    """
    mixin_key = get_mixin_key(img_key + sub_key)
    curr_time = wts if wts is not None else int(time.time())

    signed = dict(params)
    signed["wts"] = curr_time

    # 按 key 排序，并清掉值里的特殊字符。
    signed = {
        k: "".join(c for c in str(v) if c not in _FILTER_CHARS)
        for k, v in sorted(signed.items())
    }

    query = urllib.parse.urlencode(signed)
    w_rid = hashlib.md5((query + mixin_key).encode("utf-8")).hexdigest()
    signed["w_rid"] = w_rid
    return signed


def keys_from_nav(img_url: str, sub_url: str) -> tuple[str, str]:
    """从 ``nav`` 接口返回的 wbi_img.img_url / sub_url 里抠出 img_key / sub_key。

    形如 ``https://i0.hdslb.com/bfs/wbi/7cd0...77c.png`` → ``7cd0...77c``。
    """
    img_key = img_url.rsplit("/", 1)[-1].split(".", 1)[0]
    sub_key = sub_url.rsplit("/", 1)[-1].split(".", 1)[0]
    return img_key, sub_key
