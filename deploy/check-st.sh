#!/bin/bash
# 查看酒馆的运行方式与日志位置
ST=/home/ubuntu/myTavern/SillyTavern-release
PID=$(pgrep -f server.js | head -1)

echo "== ST 目录（最近改动）"
ls -lt "$ST" | head -12

echo
echo "== 日志文件"
find /home/ubuntu/myTavern -maxdepth 3 -name "*.log" -mtime -7 2>/dev/null | head -10

echo
echo "== tmux/screen"
tmux ls 2>/dev/null || echo "(无 tmux)"
screen -ls 2>/dev/null | head -5 || true

echo
echo "== 进程 $PID 的启动命令"
tr '\0' ' ' < "/proc/$PID/cmdline" 2>/dev/null; echo

echo
echo "== 进程 $PID 的工作目录"
readlink "/proc/$PID/cwd" 2>/dev/null

echo
echo "== 进程 $PID 的输出重定向"
ls -l "/proc/$PID/fd/1" "/proc/$PID/fd/2" 2>/dev/null

echo
echo "== ST data 目录"
ls -lt "$ST/data" 2>/dev/null | head -10

echo
echo "== 最近的 systemd 单元里有没有 ST"
systemctl list-units --type=service --all 2>/dev/null | grep -i silly || echo "(没有)"
