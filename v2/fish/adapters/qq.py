"""QQ 官方机器人适配器（WebSocket 接入）。

只负责收发与合并窗口，不碰任何「她」的逻辑。
"""

import asyncio
import json
import os
import pathlib
import urllib.request

import websockets

from .. import config

TOKEN_URL = "https://bots.qq.com/app/getAppAccessToken"
API = "https://api.sgroup.qq.com"
INTENTS = 1 << 25  # 群与私聊事件
WINDOW_S = config.MERGE_WINDOW_S


class QQBot:
    def __init__(self, fish, app_id: str, app_secret: str, verbose=True):
        self.fish = fish
        self.app_id = app_id
        self.app_secret = app_secret
        self.verbose = verbose

        self.token = None
        self.token_exp = 0.0
        self.seq = 0
        self.msg_seq = 1

        self.buffers: dict[str, dict] = {}
        self.busy: set[str] = set()

    # ---------- HTTP ----------
    def _http(self, path: str, method="GET", body=None, base=API):
        req = urllib.request.Request(
            f"{base}{path}",
            data=json.dumps(body).encode() if body is not None else None,
            headers={
                "authorization": f"QQBot {self.token}",
                "content-type": "application/json",
                "user-agent": "dafeiyu/2.0",
            },
            method=method,
        )
        with urllib.request.urlopen(req, timeout=20) as r:
            raw = r.read().decode()
        return json.loads(raw) if raw else {}

    def _get_token(self):
        req = urllib.request.Request(
            TOKEN_URL,
            data=json.dumps({"appId": self.app_id, "clientSecret": self.app_secret}).encode(),
            headers={"content-type": "application/json", "user-agent": "dafeiyu/2.0"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode())
        if "access_token" not in data:
            raise RuntimeError(f"换 token 失败: {data}")
        self.token = data["access_token"]
        self.token_exp = asyncio.get_event_loop().time() + float(data.get("expires_in", 7200)) - 60

    def _ensure_token(self):
        if not self.token or asyncio.get_event_loop().time() > self.token_exp:
            self._get_token()

    # ---------- 发送 ----------
    async def send(self, kind: str, target: str, msg_id, content: str):
        self.msg_seq += 1
        body = {"content": content, "msg_type": 0, "msg_seq": self.msg_seq}
        if msg_id:
            body["msg_id"] = msg_id
        path = f"/v2/groups/{target}/messages" if kind == "group" else f"/v2/users/{target}/messages"
        try:
            await asyncio.to_thread(self._http, path, "POST", body)
        except Exception as e:  # noqa: BLE001
            if self.verbose:
                print(f"[发送失败] {e}")

    # ---------- 合并窗口 ----------
    def _save_image(self, url: str, name: str):
        try:
            dest = pathlib.Path(config.MEDIA_DIR)
            dest.mkdir(parents=True, exist_ok=True)
            p = dest / f"{name}.png"
            req = urllib.request.Request(url, headers={"user-agent": "dafeiyu/2.0"})
            with urllib.request.urlopen(req, timeout=30) as r:
                p.write_bytes(r.read())
            return str(p)
        except Exception as e:  # noqa: BLE001
            print(f"[图片下载失败] {e}")
            return None

    async def enqueue(self, kind: str, target: str, msg_id: str, text: str, media=None):
        key = f"{kind}:{target}"
        buf = self.buffers.setdefault(
            key, {"texts": [], "media": [], "msg_id": msg_id, "task": None})
        if text:
            buf["texts"].append(text)
        buf["media"].extend(media or [])
        buf["msg_id"] = msg_id
        # 不要取消已经在跑的 worker：它的循环会把新消息收进去
        if key not in self.busy:
            buf["task"] = asyncio.create_task(self._worker(key, kind, target))

    async def _worker(self, key: str, kind: str, target: str):
        if key in self.busy:
            return
        self.busy.add(key)
        try:
            buf = self.buffers[key]
            while True:
                await asyncio.sleep(WINDOW_S)
                if not buf["texts"] and not buf["media"]:
                    break
                texts, buf["texts"] = buf["texts"], []
                media, buf["media"] = buf["media"], []
                if self.verbose:
                    print(f"[收到 {len(texts)} 条 / {len(media)} 图] {' / '.join(texts)[:50]}")
                if not texts and not media:
                    continue
                try:
                    segs = await asyncio.to_thread(self.fish.handle, texts or [""], media)
                except Exception as e:  # noqa: BLE001
                    print(f"[处理失败] {e}")
                    continue
                for i, s in enumerate(segs):
                    if i:
                        await asyncio.sleep(0.8)
                    await self.send(kind, target, buf["msg_id"], s)
        finally:
            self.busy.discard(key)
            b = self.buffers.get(key)
            if b is not None and not b["texts"] and not b["media"]:
                self.buffers.pop(key, None)

    # ---------- 主循环 ----------
    async def run(self):
        backoff = 2
        while True:
            try:
                self._ensure_token()
                gw = await asyncio.to_thread(self._http, "/gateway")
                url = gw["url"]
                if self.verbose:
                    print(f"[qq] 连接 {url}")
                async with websockets.connect(url, ping_interval=None, max_size=None) as ws:
                    await self._session(ws)
                backoff = 2
            except Exception as e:  # noqa: BLE001
                print(f"[qq] 断开：{e}，{backoff}s 后重连")
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60)

    async def _session(self, ws):
        hb = None
        try:
            async for raw in ws:
                pkt = json.loads(raw)
                if pkt.get("s"):
                    self.seq = pkt["s"]

                op = pkt.get("op")
                if op == 10:
                    await ws.send(json.dumps({
                        "op": 2,
                        "d": {
                            "token": f"QQBot {self.token}",
                            "intents": INTENTS,
                            "shard": [0, 1],
                            "properties": {},
                        },
                    }))
                    interval = (pkt.get("d") or {}).get("heartbeat_interval", 30000) / 1000

                    async def beat():
                        while True:
                            await asyncio.sleep(interval)
                            try:
                                await ws.send(json.dumps({"op": 1, "d": self.seq}))
                            except Exception:  # noqa: BLE001
                                return

                    hb = asyncio.create_task(beat())
                    continue

                if op == 0:
                    t = pkt.get("t")
                    if t == "READY":
                        user = (pkt.get("d") or {}).get("user", {})
                        print(f"[qq] 就绪 {user.get('username', '')}")
                    elif t == "C2C_MESSAGE_CREATE":
                        d = pkt["d"]
                        openid = (d.get("author") or {}).get("user_openid")
                        media = []
                        for i, a in enumerate(d.get("attachments") or []):
                            if (a.get("content_type") or "").startswith("image/") and a.get("url"):
                                p = await asyncio.to_thread(
                                    self._save_image, a["url"], f"{d.get('id')}_{i}")
                                if p:
                                    media.append(p)
                        if openid and (d.get("content") or media):
                            await self.enqueue("c2c", openid, d.get("id"),
                                               (d.get("content") or "").strip(), media)
                    elif t == "GROUP_AT_MESSAGE_CREATE":
                        d = pkt["d"]
                        gid = d.get("group_openid")
                        text = (d.get("content") or "").replace("<@!", "").strip()
                        if gid and text:
                            await self.enqueue("group", gid, d.get("id"), text)
        finally:
            if hb:
                hb.cancel()


def main(store, fish):
    app_id = os.environ.get("QQ_APP_ID", "")
    app_secret = os.environ.get("QQ_APP_SECRET", "")
    if not app_id or not app_secret:
        raise SystemExit("缺少 QQ_APP_ID / QQ_APP_SECRET")
    asyncio.run(QQBot(fish, app_id, app_secret).run())
