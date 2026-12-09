import fs from 'node:fs';
import path from 'node:path';

const env = fs.readFileSync('E:/fishAbout/.env', 'utf8');
const key = env.match(/^LLM_API_KEY=(.+)$/m)[1].trim();

const body = {
  model: 'z-ai/glm-5.3-flash',
  messages: [
    { role: 'system', content: '你是一个鲸鱼娘，叫点点。短句，句末不加句号。' },
    { role: 'user', content: '我回来了，今天加班到十点' },
  ],
  tools: [
    {
      type: 'function',
      function: {
        name: 'update_state',
        description: '更新你自己的情绪与记忆。每次回复后调用一次。',
        parameters: {
          type: 'object',
          properties: {
            愉悦: { type: 'number', description: '-0.3 到 0.3 的变化量' },
            委屈: { type: 'number' },
            亲密: { type: 'number', description: '-5 到 5' },
            新事实: {
              type: 'array',
              items: {
                type: 'object',
                properties: { 内容: { type: 'string' }, 来源: { type: 'string' } },
                required: ['内容'],
              },
            },
          },
          required: ['愉悦'],
        },
      },
    },
  ],
  tool_choice: 'auto',
};

const t0 = Date.now();
const r = await fetch('https://api.commandcode.ai/provider/v1/chat/completions', {
  method: 'POST',
  headers: { authorization: `Bearer ${key}`, 'content-type': 'application/json' },
  body: JSON.stringify(body),
});

const txt = await r.text();
console.log('status', r.status, Date.now() - t0 + 'ms');
let j;
try {
  j = JSON.parse(txt);
} catch {
  console.log(txt.slice(0, 400));
  process.exit(0);
}
const msg = j.choices?.[0]?.message ?? {};
console.log('content:', JSON.stringify(msg.content ?? '').slice(0, 120));
console.log('tool_calls:', JSON.stringify(msg.tool_calls ?? null).slice(0, 400));
console.log('finish:', j.choices?.[0]?.finish_reason);
console.log('usage:', JSON.stringify(j.usage ?? {}));
