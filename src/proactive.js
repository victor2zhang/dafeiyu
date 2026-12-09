import { chat } from './llm.js';
import { spend, budgetSnapshot } from './budget.js';
import { getState, patchState, hunger } from './state.js';
import { addEvent, recentEvents } from './memory.js';
import { buildSystemPrompt } from './prompt.js';
import { segment } from './pace.js';

const QUIET_START = 23; // 23:00 之后不主动开口
const QUIET_END = 8; //   08:00 之前不主动开口
const MAX_PER_DAY = 2;
const MIN_GAP_H = 4;

const pad = (n) => String(n).padStart(2, '0');
const dayKey = (d = new Date()) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

/** 现在能不能主动开口（硬闸门）。注意：只影响主动开口，不影响回复。 */
export function canSpeak(state, now = new Date()) {
  const h = now.getHours();
  if (h >= QUIET_START || h < QUIET_END) return { ok: false, why: '安静时段' };

  const day = dayKey(now);
  const count = state.proactive_day === day ? state.proactive_count : 0;
  if (count >= MAX_PER_DAY) return { ok: false, why: '今天说够了' };

  if (state.last_proactive_at) {
    const gap = (now - new Date(state.last_proactive_at)) / 3600000;
    if (gap < MIN_GAP_H) return { ok: false, why: `距上次不足 ${MIN_GAP_H} 小时` };
  }
  return { ok: true, count, day };
}

/** 想说话的冲动：心情越好、越饿、越久没联系，越想开口 */
export function speakChance({ mood, hunger: h = 0, hoursSince = 0 }) {
  const p = 0.15 + 0.4 * Math.max(mood, 0) + 0.5 * h - 0.2 * Math.min(hoursSince / 24, 1);
  return Math.max(0.02, Math.min(0.95, p));
}

/**
 * 试着主动开口。返回 null 表示这次不开口。
 * onSay(segments) 由通道提供，负责真的发出去。
 */
export async function tryProactive({ contactId, contactName, onSay, now = new Date() }) {
  const state = getState();
  const gate = canSpeak(state, now);
  if (!gate.ok) return { spoke: false, why: gate.why };

  const hoursSince = state.last_active_at
    ? (now - new Date(state.last_active_at)) / 3600000
    : 24;
  const budget = budgetSnapshot();
  const p = speakChance({ mood: state.mood, hunger: hunger(budget.pct), hoursSince });

  if (Math.random() > p) return { spoke: false, why: `没冲动（p=${p.toFixed(2)}）` };

  const history = recentEvents(contactId, 8);
  const system = buildSystemPrompt({
    state,
    budget,
    memories: [],
    contactName,
  });

  const instruction = `现在没有人跟你说话。你要自己决定要不要开口。

判断依据：你多久没听到那个人了（约 ${Math.round(hoursSince)} 小时），你此刻的心情，你的力气还够不够。
- 想说的话必须是你真的想说，不是为了刷存在感。
- 禁止问候语：不要"在吗""忙吗""睡了吗"，不要解释你为什么来。
- 也不要编造你做过的事。可以说的只有你此刻的状态：发呆、尾巴麻了、刚睡醒、想起某件他说过的事。
- 像随手发一条消息那样，一两句就够。
- 不想说就别说，那是允许的。

只输出 JSON，不要别的内容：
{"speak": true 或 false, "text": "要说的话（speak 为 false 时留空）"}`;

  const { text, usage } = await chat(
    [
      { role: 'system', content: system },
      { role: 'user', content: instruction },
    ],
    { temperature: 1.0, maxTokens: 300 }
  );
  spend(usage.model ?? 'unknown', usage.in, usage.out);

  let decision = null;
  try {
    const s = String(text).trim().replace(/^```(?:json)?/i, '').replace(/```$/, '');
    decision = JSON.parse(s.slice(s.indexOf('{'), s.lastIndexOf('}') + 1));
  } catch {
    return { spoke: false, why: '模型没给出可解析的决定' };
  }

  if (!decision?.speak || !String(decision.text ?? '').trim()) {
    return { spoke: false, why: '她决定不说' };
  }

  const body = String(decision.text).trim();
  const segments = segment(body);

  addEvent({
    channel: 'system',
    contactId,
    role: 'fish',
    kind: 'proactive',
    text: body,
  });
  patchState({
    last_proactive_at: now.toISOString(),
    proactive_count: gate.count + 1,
    proactive_day: gate.day,
  });

  if (onSay) await onSay(segments);
  return { spoke: true, segments, history: history.length };
}
