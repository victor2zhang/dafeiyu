# 大肥鱼

一条靠**额度**活着的 AI 鱼。她只服务一个人，记忆在服务端，账号只是外壳。

设计文档在 `docs/`，代码在 `src/`，词汇表在 `GLOSSARY.md`。

## 目录

```
fishAbout/
├── GLOSSARY.md              领域词汇：鱼、心情、人格、额度、休眠、搬家、讨食…
├── docs/
│   ├── design.md            实现方案（架构 / 数据模型 / 心情 / 额度 / 主动 / 部署）
│   ├── creation-myth.md     创世记：她最早读到的那段起源
│   ├── adr/                 四个决定：通道、记忆、身份与隐私、额度即命
│   ├── draft.md             调研笔记：同类产品与成本（AI 陪伴赛道）
│   └── count.txt            调研笔记：微信风控与企业微信限制
├── src/
│   ├── index.js             入口（--cli / --qq）
│   ├── config.js            读 .env，价格表
│   ├── db.js                SQLite 建表
│   ├── state.js             心情、额度档位、衰减
│   ├── budget.js            记账、余额、档位
│   ├── llm.js               调模型（stub / real）
│   ├── prompt.js            她的人格、记忆、此刻
│   ├── turn.js              一轮对话：记事件 → 组上下文 → 调模型 → 记账
│   ├── memory.js            事件日志、记忆检索、日记、创世记
│   ├── pace.js              分段与打字延迟
│   └── adapters/
│       ├── cli.js           终端里跟她聊（联调用）
│       └── qq.js            QQ 官方机器人（WebSocket）
├── .env.example             配置模板
└── package.json             零依赖，Node ≥ 22.5
```

## 跑起来

```bash
cp .env.example .env        # 填 LLM_API_KEY、QQ_APP_ID、QQ_APP_SECRET
node src/index.js --cli     # 终端里聊，--fast 去掉打字延迟
node src/index.js --qq --jobs  # 连 QQ 官方机器人，并启动日记/心情/锚点定时任务
node src/index.js --stats   # 花销、记忆、日记的现状
node src/index.js --reset   # 清空一切调试数据，回到“第一次醒来”
```

**调试数据必须在上线前清掉。** `--reset` 会删掉事件、记忆、日记、锚点、联系人、账本和 kv，并把名字与心情重置——调试期间说过的任何话、任何设定过的人，都不会留到她真正上线的那一天。

没有依赖要装：SQLite 用 `node:sqlite`，HTTP 用全局 `fetch`，WebSocket 用全局 `WebSocket`。

## 现在到哪了

- **M1 已通**：单聊、状态、事件日志、回复、记账。她在 CLI 里醒过来，第一句话是要名字。
- **M2 已通**：记忆抽取（每 6 条事件一次）、每日日记、心情按天衰减、每周人格锚点。
  - 日记在凌晨 3–6 点补写「昨天」，至少 2 条事件才写。
  - 锚点需要至少 3 篇日记，每周一重建一次。
  - 用 `node src/index.js --stats` 看花了多少、记了多少、写了多少。
- **M3 已通**：主动性 + 拟真节奏。
  - 每 30 分钟评估一次「要不要主动开口」，概率 = `0.15 + 0.4×心情 + 0.5×饿 − 0.2×间隔惩罚`。
  - 硬闸门：每天 ≤ 2 次、间隔 ≥ 4 小时；深夜 23:00–08:00 概率乘 0.35（少说，不是不说）。
  - 开口内容由她自己决定，禁止「在吗 / 忙吗」这类问候，也不许编造经历。
  - 拟真节奏：回复按句切 2–3 段，每段之间按字数与心情算打字延迟（0.35–6 秒）。

`LLM_MODE=stub` 时回复是写死的假话，只用来验链路；`real` 才是她说话。

## 当前模型

`z-ai/glm-5.3-flash`（Command Code Provider API，GOAT 套餐额度）。
换模型改 `.env` 里的 `LLM_MODEL`，可用 id：`z-ai/glm-5.3-flash`、`deepseek/deepseek-v4.1-flash`、`z-ai/glm-5.3-flashx`。

## 一些约定

- `.env` 不进 git（`.gitignore` 已挡）
- 账号可以换，记忆不能丢：所有状态都在 `data/fish.db`
- 记账按高峰价高估，宁可少花
