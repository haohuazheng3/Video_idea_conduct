"""FastAPI 入口：提供网页 + /api/extract 接口。

本地启动：
    pip install -r requirements.txt
    export BILIBILI_SESSDATA=...      # 拿 B 站字幕基本必填
    uvicorn app.main:app --reload --port 8000
然后浏览器打开 http://127.0.0.1:8000
"""

from __future__ import annotations

import contextlib
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .config import load_settings
from .extractors.base import ExtractError
from .models import ExtractRequest, ExtractResponse
from .service import extract

settings = load_settings()
_STATIC = Path(__file__).resolve().parent.parent / "static"


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.client = httpx.AsyncClient(timeout=settings.request_timeout)
    try:
        yield
    finally:
        await app.state.client.aclose()


app = FastAPI(title="视频文案提取器", version="0.1.0", lifespan=lifespan)


@app.exception_handler(ExtractError)
async def _extract_error_handler(_request, exc: ExtractError):
    return JSONResponse(status_code=exc.status, content={"error": exc.message})


@app.get("/healthz")
async def healthz():
    return {
        "ok": True,
        "bilibili_sessdata": bool(settings.bilibili_sessdata),
        "asr_enabled": settings.asr_enabled and bool(settings.openai_api_key),
    }


@app.post("/api/extract", response_model=ExtractResponse)
async def api_extract(req: ExtractRequest):
    return await extract(req, settings, app.state.client)


@app.get("/")
async def index():
    return FileResponse(_STATIC / "index.html")


if _STATIC.exists():
    app.mount("/static", StaticFiles(directory=_STATIC), name="static")
