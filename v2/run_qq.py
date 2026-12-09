"""QQ 入口：接上 QQ 官方机器人。

用法：
  python run_qq.py
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "vendor"))

from fish import config  # noqa: E402
from fish.store import Store  # noqa: E402
from fish.turn import Fish  # noqa: E402
from fish.jobs import start_jobs  # noqa: E402


def main():
    st = Store()
    fish = Fish(st)
    start_jobs(st)
    print(f"[boot] 对话 {config.CHAT_MODEL} / 快速 {config.FAST_CHAT_MODEL} / 解析 {config.STATE_MODEL}")
    print(f"[boot] 库 {config.DB_PATH}")
    from fish.adapters.qq import main as qq_main
    qq_main(st, fish)


if __name__ == "__main__":
    main()
