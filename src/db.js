import fs from 'node:fs';
import path from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import { config } from './config.js';

fs.mkdirSync(path.dirname(config.dbPath), { recursive: true });

export const db = new DatabaseSync(config.dbPath);

db.exec(`
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS events (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  ts          TEXT NOT NULL,
  channel     TEXT NOT NULL,
  account     TEXT NOT NULL DEFAULT '',
  contact_id  TEXT NOT NULL,
  role        TEXT NOT NULL,              -- user | fish | system
  kind        TEXT NOT NULL DEFAULT 'chat', -- chat | proactive | myth | move
  text        TEXT NOT NULL,
  meta        TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_contact ON events(contact_id, id);

CREATE TABLE IF NOT EXISTS contacts (
  id            TEXT PRIMARY KEY,          -- channel:external_id
  channel       TEXT NOT NULL,
  external_id   TEXT NOT NULL,
  display_name  TEXT NOT NULL DEFAULT '',
  first_seen    TEXT NOT NULL,
  note          TEXT
);

CREATE TABLE IF NOT EXISTS memories (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  ts            TEXT NOT NULL,
  kind          TEXT NOT NULL,             -- fact | preference | promise | relation
  content       TEXT NOT NULL,
  importance    REAL NOT NULL DEFAULT 0.5,
  visibility    TEXT NOT NULL DEFAULT 'public', -- public | restricted
  contact_ids   TEXT,                      -- restricted 时可见者
  source_events TEXT
);
CREATE INDEX IF NOT EXISTS idx_memories_kind ON memories(kind, id);

CREATE TABLE IF NOT EXISTS diaries (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  day     TEXT NOT NULL UNIQUE,
  content TEXT NOT NULL,
  mood    REAL
);

CREATE TABLE IF NOT EXISTS anchors (
  id           INTEGER PRIMARY KEY AUTOINCREMENT,
  week         TEXT NOT NULL UNIQUE,
  self_concept TEXT NOT NULL,
  traits       TEXT
);

CREATE TABLE IF NOT EXISTS state (
  id                 INTEGER PRIMARY KEY CHECK (id = 1),
  mood               REAL NOT NULL DEFAULT 0.1,
  name               TEXT,
  born_at            TEXT NOT NULL,
  last_active_at     TEXT,
  last_proactive_at  TEXT,
  stage              TEXT NOT NULL DEFAULT 'newborn',
  proactive_count    INTEGER NOT NULL DEFAULT 0,
  proactive_day      TEXT
);

CREATE TABLE IF NOT EXISTS ledger (
  id       INTEGER PRIMARY KEY AUTOINCREMENT,
  ts       TEXT NOT NULL,
  model    TEXT NOT NULL,
  in_tok   INTEGER NOT NULL,
  out_tok  INTEGER NOT NULL,
  cost     REAL NOT NULL,
  tier     TEXT
);

CREATE TABLE IF NOT EXISTS kv (
  k TEXT PRIMARY KEY,
  v TEXT
);
`);

export function seedState() {
  const row = db.prepare('SELECT id FROM state WHERE id = 1').get();
  if (!row) {
    db.prepare(
      'INSERT INTO state (id, mood, name, born_at, stage) VALUES (1, 0.1, NULL, ?, ?)'
    ).run(new Date().toISOString(), 'newborn');
  }
}
