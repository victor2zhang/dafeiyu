import { chat } from './llm.js';
import { spend } from './budget.js';
import { config } from './config.js';

/** 从模型输出里抠出 JSON（容忍 ```json 包裹和前后废话） */
function parseJson(text) {
  const s = String(text).trim().replace(/^```(?:json)?/i, '').replace(/```$/, '').trim();
  const start = s.search(/[[{]/);
  if (start < 0) return null;
  const end = Math.max(s.lastIndexOf(']'), s.lastIndexOf('}'));
  if (end <= start) return null;
  try {
    return JSON.parse(s.slice(start, end + 1));
  } catch {
    return null;
  }
}

const speaker = (role) => (role === 'user' ? '对方' : '她');

/**
 * 从一段对话里抽长期记忆。返回 null 表示失败（调用方据此决定是否重试）。
 */
export async function extractMemories(events) {
  if (events.length < 2) return null;

  const system = `你是记忆抽取器。从对话里抽取值得长期记住的事，只输出 JSON 数组，不要任何解释。

每项格式：
{"kind":"fact|preference|promise|relation","content":"一句话的陈述","importance":0.0~1.0,"visibility":"public|restricted","contact_ids":[]}

规则：
- 只抽对方亲口说的、或你们之间真实发生的事，不要推测、不要编。
- 小事不抽（寒暄、天气、无关紧要的感叹）。
- 对方要求保密的，visibility 填 restricted。
- 最多 5 条；没有值得记的就输出 []。`;

  const user = events.map((e) => `${speaker(e.role)}：${e.text}`).join('\n');

  const { text, usage } = await chat(
    [
      { role: 'system', content: system },
      { role: 'user', content: user },
    ],
    { temperature: 0.2, maxTokens: 600 }
  );

  spend(usage.model ?? config.model, usage.in, usage.out);

  const arr = parseJson(text);
  if (!Array.isArray(arr)) return null;

  return arr
    .filter((x) => x && typeof x.content === 'string' && x.content.trim())
    .slice(0, 5)
    .map((x) => ({
      kind: ['fact', 'preference', 'promise', 'relation'].includes(x.kind) ? x.kind : 'fact',
      content: String(x.content).trim().slice(0, 200),
      importance: Math.max(0, Math.min(1, Number(x.importance) || 0.5)),
      visibility: x.visibility === 'restricted' ? 'restricted' : 'public',
      contactIds: Array.isArray(x.contact_ids) ? x.contact_ids.map(String) : [],
    }));
}

/**
 * 把一天的事件压成一篇第一人称日记。
 */
export async function writeDiary(events, mood) {
  if (!events.length) return null;

  const system = `你在用第一人称写今天的日记。

要求：
- 200 字以内，口语，像自己写给自己看。
- 写你注意到的事、你的心情怎么变的，不要罗列条目、不要总结成报告。
- 不要提"用户""对话""消息"这类词，就写你经历的事和那个人。
- 只写这一天真实发生过的，不要编。`;

  const user = events.map((e) => `${speaker(e.role)}：${e.text}`).join('\n');
  const moodWord = mood > 0.4 ? '挺好' : mood > -0.1 ? '说不清' : '有点沉';
  const { text, usage } = await chat(
    [
      { role: 'system', content: system },
      { role: 'user', content: `${user}\n\n（你今天心里的感觉：${moodWord}）` },
    ],
    { temperature: 0.8, maxTokens: 500 }
  );

  spend(usage.model ?? config.model, usage.in, usage.out);
  const body = String(text).trim();
  return body || null;
}

/**
 * 每周由日记重建"我是谁"。
 */
export async function writeAnchor(diaries, previous) {
  if (!diaries.length) return null;

  const system = `你在重写对自己的认识。

要求：
- 300 字以内，第一人称，写"我是谁"：我在意什么、我怎么说话、我和那个人是什么关系。
- 只根据给出的日记，不要编造没发生过的经历。
- 语气要像一个人认真想了一遍，不像自我介绍。`;

  const user = diaries.map((d) => `【${d.day}】\n${d.content}`).join('\n\n');
  const tail = previous ? `\n\n（你上一版对自己的认识是：${previous}）` : '';

  const { text, usage } = await chat(
    [
      { role: 'system', content: system },
      { role: 'user', content: user + tail },
    ],
    { temperature: 0.8, maxTokens: 700 }
  );

  spend(usage.model ?? config.model, usage.in, usage.out);
  const body = String(text).trim();
  return body || null;
}
