"""提取器公共部分。"""

from __future__ import annotations


class ExtractError(Exception):
    """提取失败，message 直接面向用户。"""

    def __init__(self, message: str, *, status: int = 400):
        super().__init__(message)
        self.message = message
        self.status = status
