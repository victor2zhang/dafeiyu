"""看图：把一张图交给视觉模型，拿回一句描述。

这一版是内置能力；接口按插件的形状留（describe 进去，字出来），
以后接插件加载器时直接包一层 manifest 就行。
"""

import base64
import json
import pathlib
import urllib.request

from . import config

MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}

PROMPT = (
    "用中文描述这张图，一到两句，说清楚：主体是什么、在做什么、有没有文字。"
    "只描述看得到的，不要猜情绪，不要编。"
)


def describe(path: str) -> str:
    """返回一句描述；失败返回空串（不抛，让整轮照常进行）。"""
    try:
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if len(raw) > 8 * 1024 * 1024:
            return ""
        mime = MIME.get(p.suffix.lower(), "image/png")
        b64 = base64.b64encode(raw).decode()

        total_in = total_out = 0
        for budget in (700, 1400):
            body = {
                "model": config.VISION_MODEL,
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": PROMPT},
                        {"type": "image_url",
                         "image_url": {"url": f"data:{mime};base64,{b64}"}},
                    ],
                }],
                "max_tokens": budget,
            }
            req = urllib.request.Request(
                f"{config.BASE_URL}/chat/completions",
                data=json.dumps(body).encode(),
                method="POST",
                headers={
                    "authorization": f"Bearer {config.API_KEY}",
                    "content-type": "application/json",
                    "user-agent": "dafeiyu/2.0",
                },
            )
            with urllib.request.urlopen(req, timeout=60) as r:
                data = json.loads(r.read())
            msg = (data.get("choices") or [{}])[0].get("message") or {}
            usage = data.get("usage") or {}
            total_in += usage.get("prompt_tokens", 0)
            total_out += usage.get("completion_tokens", 0)
            text = (msg.get("content") or "").strip()
            if text:
                describe.last = (total_in, total_out)
                return text
        describe.last = (total_in, total_out)
        return ""
    except Exception as e:  # noqa: BLE001
        print(f"[vision] {type(e).__name__}: {e}")
        return ""


describe.last = (0, 0)
