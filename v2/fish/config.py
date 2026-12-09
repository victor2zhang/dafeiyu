"""配置与常量。所有可调参数集中在这里。"""

import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent  # 本地是 E:\fishAbout
V2 = pathlib.Path(__file__).resolve().parent.parent
# 部署到 /opt/dafeiyu-v2 时，.env 就在 V2 目录里
if (V2 / ".env").exists():
    ROOT = V2
elif not (ROOT / ".env").exists():
    ROOT = V2

def _load_env():
    p = ROOT / ".env"
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())

_load_env()

BASE_URL = os.environ.get("LLM_BASE_URL", "https://api.commandcode.ai/provider/v1").rstrip("/")
API_KEY = os.environ.get("LLM_API_KEY", "")
CHAT_MODEL = os.environ.get("CHAT_MODEL", "zai-org/GLM-5.3")
FAST_CHAT_MODEL = os.environ.get("FAST_CHAT_MODEL", "z-ai/glm-5.3-flash")
STATE_MODEL = os.environ.get("STATE_MODEL", "z-ai/glm-5.3-flash")
FAST_MODEL = os.environ.get("FAST_MODEL", "z-ai/glm-5.3-flash")
VISION_MODEL = os.environ.get("VISION_MODEL", "deepseek/deepseek-v4-flash-vision-exp")
MEDIA_DIR = os.environ.get("MEDIA_DIR", str(V2 / "data" / "media"))

# 输出预算：fast 给 700（六段话也装得下），deep 给 1100
CHAT_MAX_TOKENS = 700
DEEP_MAX_TOKENS = 1100

# 路由：她的状态越过这些线，就用贵模型慢慢想
ROUTE_GRIEF = 0.5
ROUTE_MOOD = -0.3
ROUTE_FATIGUE = 0.7

DB_PATH = os.environ.get("V2_DB_PATH", str(V2 / "data" / "v2.db"))

# 价格（每百万 token，美元）
PRICE_IN = 0.15
PRICE_OUT = 0.50

# 衰减（半衰期，小时）
TAU_EMOTION_H = 3.0
TAU_MOOD_D = 3.0
TAU_FATIGUE_H = 1.5          # 累来得快，缓得也快：一小时大半就回来了

# 每轮累积的疲惫（深夜加倍）
FATIGUE_PER_TURN = 0.02
FATIGUE_NIGHT = 0.04
NIGHT_HOURS = (23, 5)

# 饱和抑制：超过这个值，每轮往回拉一截
SOFT_CAP = 0.8
SOFT_PULL = 0.3

# 守门
MAX_EMOTION_DELTA = 0.30
MAX_RELATION_DELTA = 1.5
RENDER_ANCHOR_THRESHOLD = 0.25  # 超过这个值才附强度词

# 历史与记忆
HISTORY_LIMIT = 16
MEMORY_TOP_K = 4

# 上下文预算（token）：超了就按优先级砍
TOKEN_BUDGET = 4000
TOKEN_BUDGET_DEEP = 6000

# 滚动摘要：每 N 条用户消息压一次
ROLLING_EVERY = 50
ROLLING_KEEP = 2          # 注入最近几条摘要

# 日记：每天几点到几点之间补写
DIARY_HOURS = (3, 6)

# 合并窗口（秒）
MERGE_WINDOW_S = 1.2
