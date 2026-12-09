#!/bin/bash
# 统计酒馆最近几天的聊天量（粗估 token 消耗）
ST=/home/ubuntu/myTavern/SillyTavern-release/data

echo "== 最近 3 天改动过的聊天文件"
find "$ST" -path "*/chats/*" -name "*.jsonl" -mtime -3 2>/dev/null | wc -l

echo
echo "== 总消息数 / 总字符数（最近 3 天文件）"
find "$ST" -path "*/chats/*" -name "*.jsonl" -mtime -3 2>/dev/null -print0 \
  | xargs -0 cat 2>/dev/null \
  | awk 'NF' \
  | python3 -c '
import sys, json
msgs = 0
chars = 0
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    try:
        o = json.loads(line)
    except Exception:
        continue
    if not o.get("mes") and not o.get("content"):
        continue
    text = o.get("mes") or o.get("content") or ""
    if not isinstance(text, str):
        continue
    msgs += 1
    chars += len(text)
print(f"消息数 {msgs}")
print(f"字符数 {chars}")
if msgs:
    print(f"平均每条 {chars/msgs:.0f} 字符")
print(f"粗估 token（按 0.7 token/汉字）≈ {int(chars*0.7)}")
print(f"若按每轮平均 6 倍上下文重发 ≈ {int(chars*0.7*6)} token 输入")
'

echo
echo "== 今天(本地)改动的聊天文件列表"
find "$ST" -path "*/chats/*" -name "*.jsonl" -newermt "today 00:00" 2>/dev/null | head -10
