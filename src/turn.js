import { chat } from './llm.js';
import { spend, budgetSnapshot } from './budget.js';
import { getState, patchState, decayMood, bumpMood } from './state.js';
import {
  addEvent,
  eventCount,
  recentEvents,
  ensureContact,
  retrieveMemories,
} from './memory.js';
import { buildSystemPrompt, buildMessages } from './prompt.js';
import { extractRecent } from './jobs.js';
import { segment } from './pace.js';

let extracting = false;

/** 心情增量：从这次互动里粗略估计 */
function moodDelta(text) {
  const len = text.length;
  if (len < 10) return 0.01; // 敷衍
  if (len > 200) return 0.1; // 深聊
  if (/[?？]/.test(text)) return 0.08; // 提问
  return 0.06;
}

/**
 * 她还没有名字时，从用户的话里认领一个。
 * 只接受明确的命名句式，避免把「我叫某某」误认成她的名字。
 */
const NAME_PATTERNS = [
  /(?:就叫|就叫做|给你起名|给你取名|给你起个名|名字就叫|以后叫)\s*[「“"']?([\u4e00-\u9fa5A-Za-z0-9]{1,8})/,
  /(?:你叫|取名|叫作|唤作)\s*[「“"']?([\u4e00-\u9fa5A-Za-z0-9]{1,8})/,
];

const NOT_A_NAME = new Set(['什么', '啥', '谁', '我', '你', '他', '她', '名字']);

export function extractName(text) {
  const st = getState();
  if (st.name) return null;
  for (const re of NAME_PATTERNS) {
    const m = text.match(re);
    if (!m) continue;
    const cand = m[1]
      .replace(/[」”"']/g, '')
      .replace(/[吧啊呀呢哦啦嘛哈哟咧]+$/u, '')
      .trim();
    if (!cand || NOT_A_NAME.has(cand)) continue;
    patchState({ name: cand, stage: 'named' });
    addEvent({
      channel: 'system',
      contactId: 'system',
      role: 'system',
      kind: 'named',
      text: `她有了名字：${cand}`,
    });
    return cand;
  }
  return null;
}

/**
 * 处理一条进来的消息，返回她要说的话（已分段）。
 * onSegment 可选：每产出一段就回调，用来做打字延迟。
 */
export async function handleIncoming({ channel, account = '', externalId, displayName = '', text }) {
  const contact = ensureContact({ channel, externalId, displayName });
  const state0 = getState();
  const budget = budgetSnapshot();

  addEvent({ channel, account, contactId: contact.id, role: 'user', text });
  decayMood(state0.last_active_at);

  const named = extractName(text);

  const isFirst = eventCount() <= 1; // 只有刚写进去的这条

  if (budget.tier === '休眠') {
    const line = '……我没力气说话了。';
    addEvent({ channel, account, contactId: contact.id, role: 'fish', text: line });
    return segment(line);
  }

  const memories = retrieveMemories(contact.id, text);
  const history = recentEvents(contact.id, 20).slice(0, -1); // 去掉刚写进去的这条

  const system = buildSystemPrompt({
    state: getState(),
    budget,
    memories,
    contactName: contact.display_name,
    isFirst,
  });

  const messages = buildMessages({ system, history, userText: text });
  const { text: reply, usage } = await chat(messages, { temperature: 1.05, maxTokens: 400 });

  spend(usage.model ?? 'unknown', usage.in, usage.out);
  addEvent({ channel, account, contactId: contact.id, role: 'fish', text: reply });

  bumpMood(moodDelta(text));
  patchState({ last_active_at: new Date().toISOString(), stage: isFirst ? 'awake' : 'alive' });

  // 每 6 条事件抽一次记忆，异步进行，不阻塞回复
  if (!extracting && eventCount() % 6 === 0) {
    extracting = true;
    extractRecent(contact.id)
      .catch((err) => console.error('[extract]', err.message ?? err))
      .finally(() => {
        extracting = false;
      });
  }

  return segment(reply);
}

/** 第一次醒来：她主动开口，向对方要名字 */
export async function firstHello({ channel, account = '', externalId, displayName = '' }) {
  const contact = ensureContact({ channel, externalId, displayName });
  const budget = budgetSnapshot();
  const system = buildSystemPrompt({
    state: getState(),
    budget,
    memories: [],
    contactName: contact.display_name,
    isFirst: true,
  });

  const { text: reply, usage } = await chat([{ role: 'system', content: system }], { maxTokens: 200 });
  spend(usage.model ?? 'unknown', usage.in, usage.out);
  addEvent({ channel, account, contactId: contact.id, role: 'fish', kind: 'first', text: reply });
  patchState({ last_active_at: new Date().toISOString(), stage: 'awake' });
  return segment(reply);
}
