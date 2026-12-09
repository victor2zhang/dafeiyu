#!/bin/bash
echo "== screen 会话"
screen -ls 2>/dev/null

echo
echo "== screen 里抓屏（13435）"
screen -S 13435 -X hardcopy /tmp/screen-13435.txt 2>/dev/null
sleep 0.3
if [ -f /tmp/screen-13435.txt ]; then
  echo "---- 最后 20 行 ----"
  tail -20 /tmp/screen-13435.txt
else
  echo "(抓不到，可能已经不存在)"
fi

echo
echo "== 所有 node 进程"
ps -eo pid,ppid,etime,args --no-headers | grep -i node | grep -v grep

echo
echo "== 每个 node 的工作目录与端口"
for p in $(pgrep -f node); do
  cwd=$(sudo readlink "/proc/$p/cwd" 2>/dev/null)
  args=$(tr '\0' ' ' < "/proc/$p/cmdline" 2>/dev/null | cut -c1-80)
  [ -n "$cwd" ] && echo "pid=$p cwd=$cwd args=$args"
done

echo
echo "== 监听端口"
sudo ss -lntp | grep -E "LISTEN" | head -15

echo
echo "== screen 的父进程链"
SPID=$(pgrep -f "SCREEN -S 13435" | head -1)
echo "screen pid=$SPID"
[ -n "$SPID" ] && ps -o pid,ppid,etime,args -p "$SPID" --no-headers
