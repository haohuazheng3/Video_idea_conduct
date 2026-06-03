# 视频文案提取器（Bilibili / 抖音）

一个网页小工具：粘贴 B 站或抖音的视频链接，拿到**整篇文案**。
做这个是为了批量"读懂"独立创业者 / vibe coder 的视频，方便做选题、复盘。

- **Bilibili** → 走官方 / AI 字幕接口（带 WBI 签名 + 登录态）。
- **抖音** → 没有公开字幕，走 **ASR 语音转写**（兼容 OpenAI Whisper 接口）。

## 截图流程

```
粘贴链接 → 自动识别平台 → 取字幕/转写 → 展示标题/作者/时长 + 全文 → 复制 / 下载 .txt
```

## 快速开始

```bash
pip install -r requirements.txt
cp .env.example .env        # 按需填 SESSDATA / ASR
export $(grep -v '^#' .env | xargs)   # 或手动 export

uvicorn app.main:app --reload --port 8000
# 打开 http://127.0.0.1:8000
```

健康检查：`GET /healthz` 会告诉你 SESSDATA 和 ASR 是否就绪。

## 接口

```bash
curl -X POST http://127.0.0.1:8000/api/extract \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://www.bilibili.com/video/BV1SiDcB5ETs/","prefer_asr":false}'
```

返回：`platform / video_id / title / author / duration / source(subtitle|asr) / text / segments / warnings`。

## 关键配置（环境变量）

| 变量 | 说明 |
|---|---|
| `BILIBILI_SESSDATA` | B 站登录 Cookie。**拿字幕基本必填**（AI 字幕和多数人工字幕需登录态）。 |
| `ASR_ENABLED` | `1` 开启语音转写兜底（抖音必需）。 |
| `OPENAI_API_KEY` | ASR 用的 key。 |
| `OPENAI_BASE_URL` | 默认官方；可指向本地 whisper.cpp server 或第三方代理。 |
| `WHISPER_MODEL` | 默认 `whisper-1`。 |

## 已知限制 / 坦白说明

- **必须在能访问外网的机器上运行**。本仓库的开发沙箱网络是白名单的，连不上
  `api.bilibili.com` / `douyin.com`，所以联网部分**没法在沙箱里端到端验证**，
  只跑了纯逻辑（WBI 签名、链接解析、平台识别）的单测。请在你本地跑真实视频。
- **抖音很脆**：Web 接口有 a_bogus 签名 + 强风控，元信息接口随时可能失效；
  文案完全依赖 ASR。失败时会给明确提示，不会假装成功。
- **B 站 ASR 兜底未实现**：B 站音轨要从 dash playurl 抽取，本版本只做了字幕路径。
  没字幕的 B 站视频暂时拿不到文案——优先确保配置了有效 SESSDATA。
- 单个媒体文件 ASR 上限 25MB（Whisper 限制），超长视频需自行分段。

## 测试

```bash
pip install pytest
python -m pytest -q          # 纯逻辑单测，无需联网
```

## 目录

```
app/
  main.py            FastAPI 入口 + 路由
  service.py         调度：识别平台 → 字幕/ASR → 拼文案
  config.py          环境变量配置
  models.py          请求/响应模型
  extractors/
    wbi.py           B 站 WBI 签名（纯标准库，有单测）
    bilibili.py      B 站：view + player/wbi/v2 + 字幕下载
    douyin.py        抖音：短链/ID 解析 + 元信息（尽力而为）
  asr/whisper.py     Whisper 兼容转写
static/index.html    单页前端
tests/               WBI 与链接解析单测
```
