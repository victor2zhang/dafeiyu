# 大肥鱼 · 实现方案（v0.1）

一只靠**额度**活着的 AI 鱼。单进程 Node/TypeScript，SQLite 存一切，QQ 官方机器人当第一版**通道**，跑在 VPS 的一个 Docker 容器里。

## 形状

```
QQ 官方机器人 ──ws──▶ adapters/qq ──▶ core/turn ──▶ 模型 ──▶ 分段发送
                                          │
                              state / memory / budget
                                          │
                          jobs：日记、人格锚点、主动决策、备份
                                          │
                                    /data/fish.db
```

- `adapters/qq`：WebSocket 接入，把平台事件标准化成 `Incoming{channel, account, contactId, text, at}`
- `adapters/cli`、`adapters/telegram`：联调用的临时**通道**，实现同一个接口（`/adapters/*` 只做收发，不含任何**鱼**的逻辑）
- `core/turn`：组上下文 → 调模型 → 写回 → 记账
- `core/state`：**心情**、**额度**档位、阶段、名字
- `memory`：**事件日志** / **记忆** / **日记** / **人格锚点** / **创世记**
- `jobs`：每日压缩、每周锚点、主动决策、每日备份
- `budget`：逐次记账与**闸门**

## 数据模型

| 表 | 关键字段 | 说明 |
|---|---|---|
| `events` | id, ts, channel, account, contact_id, role, kind, text, meta | **事件日志**，只增不删 |
| `contacts` | id, channel, external_id, display_name, first_seen, note | 联系人 |
| `memories` | id, ts, kind, content, importance, visibility, contact_ids, source_event_ids | 长期**记忆** |
| `diaries` | id, day, content, mood_snapshot | **日记** |
| `anchors` | id, week, self_concept, traits_json | **人格锚点** |
| `state` | mood, name, born_at, last_active_at, last_proactive_at, stage | 单行 |
| `ledger` | id, ts, model, tokens_in, tokens_out, cost_micro, tier_after | **额度**账本 |

## 一轮对话

1. 收到消息 → 写 `events`（raw）
2. 查**额度**档位；为 `sleeping` 则只回一句“我还没醒”类短句或直接不调模型
3. 组装上下文：状态卡 + **创世记** + **人格锚点** + 最近 20 条 `events` + 检索 3–5 条 `memories`（按**权限标记**过滤）
4. 调 `deepseek-flash`（temperature 0.9）
5. 回复按句切 2–3 段，按**拟真节奏**发送
6. 写 `events`（assistant）、更新 `state.mood`、记账
7. 每 3–5 轮异步抽**记忆**（模型输出 JSON：事实 / 偏好 / 承诺 / 关系事件 + 重要度 + **权限标记**）

## 心情

`mood ∈ [-1, 1]`

- 衰减：每天 −0.04
- 互动：+0.06 基础；深聊（>200 字或提问）+0.10；被夸 +0.08；敷衍（<10 字）+0.01
- 连续 3 天无互动：`mood` 低于 −0.3 时进入“闹脾气”，口吻变酸，但**成长不回退**（ADR 0004）
- 影响：主动概率、句子长度、是否提要求、是否愿意分享**见闻**

## 额度

价格表（元 / 百万 tokens，2026-12 `deepseek-flash`）：输入未命中缓存 1（空闲）/2（高峰），命中 0.02/0.04，输出 4/8。

- 记账粒度：每次 API 调用
- 档位：>30% 充裕；10–30% 紧；<10% 快见底；0 → `sleeping`
- “紧”：少浏览、话变短；**主动概率上调**，内容转向**讨食**
- “快见底”：不再浏览，但**主动频率提到最高**，只为了要饭
- 2% 时她说最后一句话，然后安静；0% 进入 `sleeping`
- `MONTHLY_BUDGET` 环境变量，一键调整

## 主动性

`p = 0.15 + 0.4 × max(mood, 0) + 0.3 × 有新见闻 + 0.5 × 饥饿感 − 0.2 × min(距上次主动小时 / 24, 1)`

- **饥饿感** = 1 − 余额百分比，`p` 上限 0.95。**饿会让她更想找你，而不是更沉默**
- **闸门**：每天 ≤ 2 次；间隔 ≥ 4h；**深夜 23:00–08:00 只是把概率乘 0.35，不是禁言**（用户明确说可以被打扰，但她也该说得更短）
- 由模型判断“现在有没有值得说的”，输出 `{speak: bool, text?, reason}`
- 连续两次模型说“不说”，当日不再询问；但**讨食**的判断不受此限
- 讨食不是乞讨：不哭穷、不卖惨，用她自己的方式说（“今天只看了三个帖子”“你是不是把我忘了”“我快没电了”）

## 拟真节奏

- 延迟 = `min(8s, 0.8 + 0.02 × 字数 + 0.5 × 兴奋度)`
- 分段：>60 字按句切 2–3 条，条间 0.5–1.5s
- 第一版不做错字、撤回

## 隐私

- `memories.visibility = 'public' | 'restricted'`，受限时 `contact_ids` 列出可见者
- 组装上下文时在 SQL 层过滤，**不靠 prompt 约束**
- 她能看到自己无权说出的**记忆**；模型侧只要求“知道但不说”

## 部署

- `Dockerfile` + `docker-compose.yml`，容器内单进程
- 卷 `/data`（SQLite + 备份），日志走 stdout
- QQ 官方机器人：WebSocket 出站，不需公网、不需备案、不需域名
- 备份：每日 03:00 `sqlite3 .backup` → `rclone`/`rsync` 到树莓派（回家后配）
- 环境变量：`QQ_APPID`、`QQ_SECRET`、`DEEPSEEK_API_KEY`、`MONTHLY_BUDGET`、`TZ=Asia/Shanghai`

## 验收

1. 一周后她能主动提起你三天前随口说的一件小事
2. 你三天不理她，她的第一句话能听出来
3. 同一句话在不同**通道**说，她知道是同一个人
4. **额度**低于 10% 时，她的话里出现焦虑，且不再主动浏览
5. 你说过“别告诉别人”的事，第三方问她，她说不上来

## 里程碑

| | 内容 |
|---|---|
| M1（第 1 周） | CLI + Telegram 临时**通道** + 单聊 + 状态 + **事件日志** + 回复（QQ 审核并行） |
| M2（第 2 周） | **记忆**检索 + **日记** + **心情** |
| M3（第 3 周） | 主动行为 + 拟真节奏 + **人格锚点** |
| M4（回家后） | 真号 + 树莓派协议端（Lagrange V2）+ **搬家**演练 |

## 非目标

- 语音、形象动画、多模态
- 多租户、对外服务
- 朋友圈 / 说说自动化（手动养号，见 ADR 0001）

## 成本

每天 50 轮、每轮约 3k 输入 + 0.5k 输出：**7–15 元/月**；免费浏览开闸后按**闸门**上限估算约再加 5–10 元/月。
