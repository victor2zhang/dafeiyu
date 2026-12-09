import { db } from './db.js';
import { getState, patchState, decayMood } from './state.js';
import { addEvent, addMemory, recentEvents, lastDiary, lastAnchor } from './memory.js';
import { extractMemories, writeDiary, writeAnchor } from './extract.js';
import { tryProactive } from './proactive.js';

const pad = (n) => String(n).padStart(2, '0');

export function localDay(d = new Date()) {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function dayRange(day) {
  const start = new Date(`${day}T00:00:00`);
  const end = new Date(start.getTime() + 86400000);
  return [start.toISOString(), end.toISOString()];
}

function isoWeek(d = new Date()) {
  const t = new Date(Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()));
  const dayNum = t.getUTCDay() || 7;
  t.setUTCDate(t.getUTCDate() + 4 - dayNum);
  const yearStart = new Date(Date.UTC(t.getUTCFullYear(), 0, 1));
  const week = Math.ceil(((t - yearStart) / 86400000 + 1) / 7);
  return `${t.getUTCFullYear()}-W${pad(week)}`;
}

function kvGet(k) {
  return db.prepare('SELECT v FROM kv WHERE k = ?').get(k)?.v ?? null;
}
function kvSet(k, v) {
  db.prepare('INSERT INTO kv (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v').run(k, v);
}

function eventsBetween(fromISO, toISO) {
  return db
    .prepare('SELECT * FROM events WHERE ts >= ? AND ts < ? AND role != ? ORDER BY id')
    .all(fromISO, toISO, 'system');
}

/** 当天还没写过日记的话，补一篇（默认写"昨天"） */
export async function runDiaryIfDue(now = new Date()) {
  const yesterday = localDay(new Date(now.getTime() - 86400000));
  if (kvGet('lastDiaryDay') === yesterday) return null;

  const [from, to] = dayRange(yesterday);
  const events = eventsBetween(from, to).filter((e) => e.kind !== 'named');
  if (events.length < 2) {
    kvSet('lastDiaryDay', yesterday);
    return null;
  }

  const mood = getState().mood;
  const body = await writeDiary(events, mood);
  if (!body) return null;

  db.prepare('INSERT OR REPLACE INTO diaries (day, content, mood) VALUES (?, ?, ?)').run(yesterday, body, mood);
  addEvent({
    channel: 'system',
    contactId: 'system',
    role: 'system',
    kind: 'diary',
    text: `写完了 ${yesterday} 的日记`,
  });
  kvSet('lastDiaryDay', yesterday);
  return body;
}

/** 每周一次，用最近 7 篇日记重建自我认知 */
export async function runAnchorIfDue(now = new Date()) {
  const week = isoWeek(now);
  if (kvGet('lastAnchorWeek') === week) return null;

  const days = db.prepare('SELECT * FROM diaries ORDER BY day DESC LIMIT 7').all();
  if (days.length < 3) return null;

  const prev = lastAnchor()?.self_concept ?? null;
  const body = await writeAnchor(days, prev);
  if (!body) return null;

  db.prepare('INSERT OR REPLACE INTO anchors (week, self_concept) VALUES (?, ?)').run(week, body);
  addEvent({
    channel: 'system',
    contactId: 'system',
    role: 'system',
    kind: 'anchor',
    text: `重建了一次自我认知（${week}）`,
  });
  kvSet('lastAnchorWeek', week);
  return body;
}

/** 每天衰减一次心情 */
export function decayOncePerDay(now = new Date()) {
  const today = localDay(now);
  if (kvGet('lastDecayDay') === today) return null;
  const st = getState();
  const mood = decayMood(st.last_active_at);
  kvSet('lastDecayDay', today);
  return mood;
}

/** 从最近的对话里抽记忆（每 N 轮触发一次） */
export async function extractRecent(contactId, limit = 12) {
  const events = recentEvents(contactId, limit).filter((e) => e.role === 'user' || e.role === 'fish');
  if (events.length < 2) return [];

  const mems = await extractMemories(events);
  if (!mems) return [];

  for (const m of mems) {
    addMemory({
      kind: m.kind,
      content: m.content,
      importance: m.importance,
      visibility: m.visibility,
      contactIds: m.visibility === 'restricted' ? m.contactIds : [],
      sourceEvents: events.slice(-4).map((e) => e.id),
    });
  }
  return mems;
}

/** 常驻调度：每分钟检查一次，到点就干活 */
export function startJobs({ intervalMs = 60_000, onProactive = null } = {}) {
  let lastProactiveCheck = 0;

  const tick = async () => {
    try {
      decayOncePerDay();
      const hour = new Date().getHours();
      if (hour >= 3 && hour < 6) {
        await runDiaryIfDue();
        if (new Date().getDay() === 1) await runAnchorIfDue();
      }

      // 每 30 分钟评估一次“要不要主动开口”
      if (onProactive && Date.now() - lastProactiveCheck >= 30 * 60 * 1000) {
        lastProactiveCheck = Date.now();
        const r = await tryProactive(onProactive);
        if (r.spoke) console.log('[proactive] 她主动开口了');
        else if (process.env.PROACTIVE_DEBUG === '1') console.log('[proactive] 没开口：', r.why);
      }
    } catch (err) {
      console.error('[jobs]', err.message ?? err);
    }
  };

  tick();
  const timer = setInterval(tick, intervalMs);
  timer.unref?.();
  return timer;
}
