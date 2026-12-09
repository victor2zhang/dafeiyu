# 交接：2026-12-06 夜

## 现在是什么状态

泡泡跑在 VPS 上（`82.157.166.41`，`/opt/dafeiyu`），systemd 托管，开机自启。
本机关掉不影响她——她走 QQ 出站连接，不需要任何入站端口。

| 项 | 值 |
|---|---|
| 模型 | `z-ai/glm-5.3-flash`（Command Code Provider API，GOAT 额度） |
| 成本 | 约 $0.0002–0.0004 / 轮，$100 额度够很久 |
| 服务 | `fish.service`（active），`sillytavern.service`（active，8000） |
| 备份 | 每天 04:20 → `/opt/dafeiyu/backups/`，保留 14 天 |
| 数据库 | `/opt/dafeiyu/data/fish.db` |

## 今天做完的

- 记忆抽取、每日日记、心情衰减、每周人格锚点
- 主动性（每天 ≤2 次、间隔 4h、深夜概率降到 35%——不是禁言）
- 拟真节奏（分段 + 打字延迟）
- 去 AI 味：禁比喻/排比/升华，句子不超 15 字，**句末不加句号**
- 鲸鱼娘设定（蓝发、头侧耳鳍、鲸尾，无背鳍）
- 头像：`assets/avatar-qq.jpg`
- 上云 + 定时备份
- 清掉一个 11/25 留下的空 screen 会话

## 明天待办

1. **酒馆 8000 公网暴露**：选一个（安全组放行 IP / 只听 127.0.0.1 + SSH 隧道 / basic auth）
2. **换新 key**：现在这把进过三次聊天记录
3. **重置 QQ AppSecret**：同样进过聊天记录
4. **改机器人名**：现在叫「鱼-测试版」
5. 观察她的主动性是否自然（明早 8 点后）
6. 决定调试数据留不留（`node src/index.js --reset` 清空，在 VPS 上跑要带 `/opt/node24/bin/node`）

## 常用命令

```bash
ssh dafeiyu
sudo systemctl status fish
sudo journalctl -u fish -f
sudo systemctl restart fish
```

本地开发：

```powershell
node src\index.js --cli --fast
node src\index.js --stats
```
