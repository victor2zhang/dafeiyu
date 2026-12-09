# 在 SillyTavern 里用 Command Code

你不用单独申请什么——**就是泡泡在用的那把 key、那个地址**。

## 填什么

打开 SillyTavern → 顶部 **插头图标（API 连接）** → Chat Completion 设置：

| 字段 | 填 |
|---|---|
| Chat Completion Source | **Custom (OpenAI-compatible)** |
| Custom Endpoint (Base URL) | `https://api.commandcode.ai/provider/v1` |
| API Key | 你的 `user_...` key（`E:\fishAbout\.env` 里的 `LLM_API_KEY`） |
| Model | 见下表 |

## 模型会不会自动列出来

**会。** ST 的 Custom 模式在填完 Base URL 和 Key 后，点 **Connect** 会请求 `GET {Base URL}/models`，把返回的模型填进下拉框。

Command Code 的这个端点确实实现了 `/models`——我之前拉过，返回 **112 个模型**，每个带 `context_length` 和 `supported_endpoints`。

**但要注意**：下拉里会有 Claude 系列，那些**在 ST 里选不了**——它们只支持 `/messages`（Anthropic 格式），ST 这个模式走的是 `/chat/completions`。选了会报错。

如果 Connect 拉不出来，手工填模型名也能用。

## 推荐模型

| 模型 id | 价格（输入/输出，每百万） | 说明 |
|---|---|---|
| `z-ai/glm-5.3-flash` | $0.15 / $0.50 | 泡泡在用，便宜、快、1M 上下文 |
| `zai-org/GLM-5.4` | $1.40 / $4.40 | 更聪明，但额度只有 $15 档 |
| `deepseek/deepseek-v4.1-flash` | $0.15 / $0.60 | 便宜，但它是**推理模型**，正文可能为空 |
| `z-ai/glm-5.3-flashx` | $0.37 / $1.25 | 标称高速，实测没更快 |

**建议先用 `z-ai/glm-5.3-flash`**：和泡泡同款，价格最低，1M 上下文够你塞整本世界书。

## 成本感受

酒馆一轮大概 3–8k 输入（带角色卡、世界书、历史）+ 500 输出：

- 用 GLM-5.3 Flash：**一轮约 $0.001**，也就是 **一毛钱能聊 100 轮**
- 用 GLM-5.4：一轮约 $0.01，贵十倍

$100 额度玩酒馆，GLM-5.3 Flash 能撑很久。

## 常见问题

| 现象 | 原因 |
|---|---|
| 401 / 403 | key 错了，或额度用完；先 `curl -H "Authorization: Bearer <key>" https://api.commandcode.ai/provider/v1/models` 验一下 |
| 选 Claude 报错 | 它只有 `/messages`，ST 这个模式用不了 |
| 回复很慢 | 它的服务器在美/欧/新，TTFT 1.5–2.6 秒；不是你的网络问题 |
| 下拉框是空的 | 点 Connect 重新拉；仍不行就手工填 id |
