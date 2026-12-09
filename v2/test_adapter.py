"""测试 QQ 适配器的合并窗口（不连 QQ，用假鱼）。

用法：python test_adapter.py
"""

import asyncio
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "vendor"))

from fish.adapters.qq import QQBot  # noqa: E402


class StubFish:
    def __init__(self):
        self.calls = []

    def handle(self, texts):
        self.calls.append(list(texts))
        time.sleep(0.3)
        return [f"回：{'|'.join(texts)}"]


class TestBot(QQBot):
    def __init__(self, fish):
        super().__init__(fish, "x", "y", verbose=False)
        self.sent = []

    async def send(self, kind, target, msg_id, content):
        self.sent.append(content)


async def case(name, steps):
    fish = StubFish()
    bot = TestBot(fish)
    for delay, text in steps:
        await asyncio.sleep(delay)
        await bot.enqueue("c2c", "u1", "m1", text)
    await asyncio.sleep(6)
    print(f"{name}")
    print(f"  收到批次：{fish.calls}")
    print(f"  发出：{bot.sent}")
    print()


async def main():
    await case("① 两条间隔 0.3s（应合并成一次）", [(0, "在吗"), (0.3, "我问你个事")])
    await case("② 三条连发", [(0, "在吗"), (0.2, "喂"), (0.4, "理我")])
    await case("③ 第一条等回完再发（应分成两轮）", [(0, "在吗"), (5.0, "我又来了")])
    await case("④ 她生成到一半你又发一条（应两轮，不丢）", [(0, "在吗"), (1.5, "等等")])


if __name__ == "__main__":
    asyncio.run(main())
