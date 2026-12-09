import fs from 'node:fs';
import { db } from './db.js';
import { config } from './config.js';

// ---------- 事件日志 ----------

export function addEvent({ channel, account = '', contactId, role, kind = 'chat', text, meta = null }) {
  db.prepare(
    `INSERT INTO events (ts, channel, account, contact_id, role, kind, text, meta)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?)`
  ).run(
    new Date().toISOString(),
    channel,
    account,
    contactId,
    role,
    kind,
    text,
    meta ? JSON.stringify(meta) : null
  );
}

export function eventCount() {
  return db.prepare('SELECT COUNT(*) AS n FROM events').get().n;
}

export function recentEvents(contactId, limit = 20) {
  const rows = db
    .prepare('SELECT * FROM events WHERE contact_id = ? ORDER BY id DESC LIMIT ?')
    .all(contactId, limit);
  return rows.reverse();
}

// ---------- 联系人 ----------

export function ensureContact({ channel, externalId, displayName = '' }) {
  const id = `${channel}:${externalId}`;
  const row = db.prepare('SELECT * FROM contacts WHERE id = ?').get(id);
  if (row) return row;
  db.prepare(
    'INSERT INTO contacts (id, channel, external_id, display_name, first_seen) VALUES (?, ?, ?, ?, ?)'
  ).run(id, channel, externalId, displayName, new Date().toISOString());
  return db.prepare('SELECT * FROM contacts WHERE id = ?').get(id);
}

// ---------- 记忆 ----------

export function addMemory({ kind, content, importance = 0.5, visibility = 'public', contactIds = [], sourceEvents = [] }) {
  db.prepare(
    `INSERT INTO memories (ts, kind, content, importance, visibility, contact_ids, source_events)
     VALUES (?, ?, ?, ?, ?, ?, ?)`
  ).run(
    new Date().toISOString(),
    kind,
    content,
    importance,
    visibility,
    contactIds.length ? JSON.stringify(contactIds) : null,
    sourceEvents.length ? JSON.stringify(sourceEvents) : null
  );
}

function tokenize(text) {
  const out = new Set();
  const cleaned = String(text).toLowerCase();
  for (const w of cleaned.split(/[^\p{L}\p{N}]+/u)) {
    if (w.length >= 2) out.add(w);
  }
  // 中文按二元切分，弥补分词缺失
  for (const seg of cleaned.match(/[\u4e00-\u9fff]+/g) ?? []) {
    for (let i = 0; i < seg.length - 1; i++) out.add(seg.slice(i, i + 2));
  }
  return [...out];
}

export function retrieveMemories(contactId, query, limit = 4) {
  const rows = db
    .prepare(`SELECT * FROM memories WHERE visibility = 'public' OR contact_ids LIKE ?`)
    .all(`%${contactId}%`);

  const terms = tokenize(query);
  const now = Date.now();

  return rows
    .map((r) => {
      const hit =
        terms.length === 0
          ? 0
          : terms.filter((t) => r.content.toLowerCase().includes(t)).length / terms.length;
      const ageDays = (now - new Date(r.ts).getTime()) / 86400000;
      const recency = Math.exp(-ageDays / 30);
      return { ...r, score: 0.5 * r.importance + 0.3 * recency + 0.4 * hit };
    })
    .filter((r) => r.score > 0.28)
    .sort((a, b) => b.score - a.score)
    .slice(0, limit);
}

// ---------- 日记 / 锚点 / 创世记 ----------

export function lastDiary() {
  return db.prepare('SELECT * FROM diaries ORDER BY day DESC LIMIT 1').get();
}

export function diaryFor(day) {
  return db.prepare('SELECT * FROM diaries WHERE day = ?').get(day);
}

export function countMemories() {
  return db.prepare('SELECT COUNT(*) AS n FROM memories').get().n;
}

export function countDiaries() {
  return db.prepare('SELECT COUNT(*) AS n FROM diaries').get().n;
}

export function countAnchors() {
  return db.prepare('SELECT COUNT(*) AS n FROM anchors').get().n;
}

// ---------- kv ----------

export function getKv(k) {
  return db.prepare('SELECT v FROM kv WHERE k = ?').get(k)?.v ?? null;
}

export function setKv(k, v) {
  db.prepare('INSERT INTO kv (k, v) VALUES (?, ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v').run(k, v);
}

export function lastAnchor() {
  return db.prepare('SELECT * FROM anchors ORDER BY week DESC LIMIT 1').get();
}

let mythCache = null;
export function getMyth() {
  if (mythCache !== null) return mythCache;
  try {
    const raw = fs.readFileSync(config.mythPath, 'utf8');
    // 去掉标题与引用块，只留正文
    mythCache = raw
      .split('\n')
      .filter((l) => !l.startsWith('#') && !l.startsWith('>') && l.trim() !== '---')
      .join('\n')
      .trim();
  } catch {
    mythCache = '';
  }
  return mythCache;
}
