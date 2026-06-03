"""各平台的文案提取器。"""

from .bilibili import BilibiliExtractor
from .douyin import DouyinExtractor

__all__ = ["BilibiliExtractor", "DouyinExtractor"]
