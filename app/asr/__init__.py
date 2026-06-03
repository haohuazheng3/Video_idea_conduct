"""ASR（语音转写）兜底：视频没有字幕时，下音频转文字。"""

from .whisper import transcribe_media_url

__all__ = ["transcribe_media_url"]
