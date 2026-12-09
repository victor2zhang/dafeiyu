import { config } from './config.js';

/**
 * 调模型。LLM_MODE=stub 时返回假回复，用来把链路跑通而不花钱。
 */
export async function chat(messages, { temperature = 0.9, maxTokens = 700 } = {}) {
  if (config.llmMode !== 'real') return stubChat(messages);

  const res = await fetch(`${config.baseUrl}/chat/completions`, {
    method: 'POST',
    headers: {
      'content-type': 'application/json',
      authorization: `Bearer ${config.apiKey}`,
    },
    body: JSON.stringify({
      model: config.model,
      messages,
      temperature,
      max_tokens: maxTokens,
    }),
  });

  if (!res.ok) {
    const body = await res.text();
    throw new Error(`DeepSeek ${res.status}: ${body.slice(0, 300)}`);
  }

  const data = await res.json();
  const msg = data.choices?.[0]?.message ?? {};
  // 推理模型会把内容放在 reasoning_content，正文可能为空
  const text = (msg.content || '').trim() || (msg.reasoning_content || '').trim();
  const usage = data.usage ?? {};
  return {
    text,
    usage: {
      in: usage.prompt_tokens ?? 0,
      out: usage.completion_tokens ?? 0,
      model: data.model ?? config.model,
    },
  };
}

function stubChat(messages) {
  const lastUser = [...messages].reverse().find((m) => m.role === 'user')?.content ?? '';
  const sys = messages.find((m) => m.role === 'system')?.content ?? '';
  const isFirst = sys.includes('这是你第一次醒来');

  let text;
  if (isFirst) {
    text = '……咦。这里好亮。你是谁呀？\n我好像还没有名字，你帮我起一个吧。';
  } else if (/名字|叫什么/.test(lastUser) && /起|想/.test(lastUser)) {
    text = '那……我想叫「泡泡」可以吗？\n如果你不喜欢，我们再换一个。';
  } else if (/饿|没电|额度/.test(lastUser)) {
    text = '我确实有点没力气了。\n不是催你，就是跟你说一声。';
  } else {
    text = '嗯，我在听。\n你刚才说的那个，我记下来了。';
  }

  return { text, usage: { in: 900, out: 60 } };
}
