"""OpenAI 兼容客户端。只用标准库。"""

import json
import urllib.request
import urllib.error

from . import config


class LlmError(RuntimeError):
    pass


def chat(messages, model=None, max_tokens=400, temperature=1.0, timeout=90):
    payload = {
        "model": model or config.CHAT_MODEL,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    req = urllib.request.Request(
        f"{config.BASE_URL}/chat/completions",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "authorization": f"Bearer {config.API_KEY}",
            "content-type": "application/json",
            # urllib 默认 UA 会被 Cloudflare 拦（403 / 1010）
            "user-agent": "dafeiyu/2.0 (+python-urllib)",
            "accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise LlmError(f"HTTP {e.code}: {e.read()[:300]!r}") from e
    except Exception as e:  # noqa: BLE001
        raise LlmError(str(e)) from e

    msg = (data.get("choices") or [{}])[0].get("message") or {}
    choice = (data.get("choices") or [{}])[0]
    text = (msg.get("content") or "").strip()
    usage = data.get("usage") or {}
    return {
        "text": text,
        "reasoning": (msg.get("reasoning_content") or ""),
        "finish": choice.get("finish_reason"),
        "model": data.get("model") or payload["model"],
        "in": usage.get("prompt_tokens", 0),
        "out": usage.get("completion_tokens", 0),
    }


def chat_text(messages, model=None, max_tokens=700, temperature=1.0, attempts=2):
    """要正文的调用：推理模型可能把预算全花在思考上，空了就加大预算重试。

    返回的 in/out 是所有尝试的累计（钱是真花了）。
    """
    total_in = total_out = 0
    last = None
    for i in range(attempts):
        r = chat(
            messages,
            model=model,
            max_tokens=max_tokens * (2 ** i),
            temperature=temperature,
        )
        total_in += r["in"]
        total_out += r["out"]
        r["attempts"] = i + 1
        last = r
        if r["text"]:
            break
        if r.get("finish") != "length":
            break
    if last is not None:
        last["in"], last["out"] = total_in, total_out
    return last


def estimate_tokens(text: str) -> int:
    """粗估 token：汉字约 0.7，其它约 0.3。宁可高估。"""
    cjk = sum(1 for ch in text if "\u4e00" <= ch <= "\u9fff")
    other = len(text) - cjk
    return int(cjk * 0.7 + other * 0.3) + 1


LEAK_MARKERS = (
    "# 你是谁",
    "# 硬规则",
    "# 你此刻",
    "# 你会的事",
    "# 你做不到的事",
    "你是一个鲸鱼娘",
    "## 情绪（五轴",
    "# 你是状态估算器",
)


def looks_broken(text: str) -> bool:
    """模型有时会把 system prompt 复读出来，这种回复不能用。"""
    return any(m in text for m in LEAK_MARKERS)


def strip_leak(text: str) -> str:
    out = text
    for m in LEAK_MARKERS:
        i = out.find(m)
        if i > 0:
            out = out[:i]
    return out.strip()


def extract_json(text: str):
    """从模型输出里抠 JSON，容忍 ```json 包裹和前后废话。"""
    s = text.strip()
    if s.startswith("```"):
        s = s.split("\n", 1)[-1]
        if s.endswith("```"):
            s = s[:-3]
    start = min([i for i in (s.find("{"), s.find("[")) if i >= 0], default=-1)
    if start < 0:
        return None
    end = max(s.rfind("}"), s.rfind("]"))
    if end <= start:
        return None
    try:
        return json.loads(s[start : end + 1])
    except json.JSONDecodeError:
        return None
