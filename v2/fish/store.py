"""SQLite 存储：事件、状态、状态日志、记忆、账本。"""

import json
import sqlite3
import pathlib
from datetime import datetime, timezone

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  channel TEXT NOT NULL,
  role TEXT NOT NULL,          -- user | fish
  text TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS state (
  id INTEGER PRIMARY KEY CHECK (id = 1),
  joy REAL DEFAULT 0, trust REAL DEFAULT 0, arousal REAL DEFAULT 0,
  fatigue REAL DEFAULT 0, grievance REAL DEFAULT 0,
  mood REAL DEFAULT 0,
  intimacy REAL DEFAULT 0, passion REAL DEFAULT 0, commitment REAL DEFAULT 0,
  attachment TEXT DEFAULT '安全型',
  inner_state TEXT DEFAULT '',
  name TEXT DEFAULT NULL,
  capabilities TEXT DEFAULT '["聊天"]',
  last_active TEXT DEFAULT NULL,
  proactive_count INTEGER DEFAULT 0,
  proactive_day TEXT DEFAULT NULL
);

CREATE TABLE IF NOT EXISTS state_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  before_json TEXT, after_json TEXT,
  reason TEXT, evidence TEXT, clamped TEXT
);

CREATE TABLE IF NOT EXISTS memories (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL,           -- event | pattern | fact | preference | promise
  content TEXT NOT NULL,
  evidence TEXT NOT NULL,
  count INTEGER DEFAULT 1,
  importance REAL DEFAULT 0.5,
  tags TEXT DEFAULT '',
  embedding BLOB DEFAULT NULL,
  created TEXT NOT NULL,
  last_seen TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ledger (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  model TEXT NOT NULL,
  in_tok INTEGER, out_tok INTEGER, cost REAL, purpose TEXT
);

CREATE TABLE IF NOT EXISTS digests (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  kind TEXT NOT NULL,           -- rolling | diary
  text TEXT NOT NULL,
  from_event INTEGER, to_event INTEGER
);

CREATE TABLE IF NOT EXISTS kv (
  k TEXT PRIMARY KEY,
  v TEXT
);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _bigrams(s: str):
    s = "".join(ch for ch in s if ch.strip())
    for p in ("他", "她", "的", "了", "今天", "最近", "这周", "老是", "又", "已经", "还是"):
        s = s.replace(p, "")
    return {s[i : i + 2] for i in range(len(s) - 1)}


# 这几种记忆共用一套去重
SAME_FAMILY = ("fact", "event", "pattern")


class Store:
    def __init__(self, path: str | None = None):
        pathlib.Path(path or config.DB_PATH).parent.mkdir(parents=True, exist_ok=True)
        # isolation_level=None → autocommit；配合 busy_timeout 容忍跨线程写入
        self.db = sqlite3.connect(
            path or config.DB_PATH, check_same_thread=False,
            timeout=15, isolation_level=None,
        )
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA busy_timeout=15000")
        self.db.executescript(SCHEMA)
        self.db.execute("INSERT OR IGNORE INTO state (id) VALUES (1)")
        # 轻量迁移：补上后加的列
        cols = {r["name"] for r in self.db.execute("PRAGMA table_info(state)")}
        if "state_text" not in cols:
            self.db.execute("ALTER TABLE state ADD COLUMN state_text TEXT DEFAULT ''")

        # 有视觉模型就把「看图」算进她的能力
        if config.VISION_MODEL:
            row = self.db.execute("SELECT capabilities FROM state WHERE id = 1").fetchone()
            caps = json.loads(row["capabilities"] or "[]") if row else []
            if "看图" not in caps:
                caps.append("看图")
                self.db.execute("UPDATE state SET capabilities = ? WHERE id = 1",
                                (json.dumps(caps, ensure_ascii=False),))
        self.db.commit()

    # ---------- 事件 ----------
    def add_event(self, role: str, text: str, channel: str = "cli") -> int:
        cur = self.db.execute(
            "INSERT INTO events (ts, channel, role, text) VALUES (?,?,?,?)",
            (now_iso(), channel, role, text),
        )
        self.db.commit()
        return cur.lastrowid

    def recent_events(self, limit: int = config.HISTORY_LIMIT):
        rows = self.db.execute(
            "SELECT * FROM events WHERE role != 'system' ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return list(reversed(rows))

    # ---------- 状态 ----------
    def get_state(self) -> dict:
        row = dict(self.db.execute("SELECT * FROM state WHERE id = 1").fetchone())
        row["capabilities"] = json.loads(row.get("capabilities") or "[]")
        return row

    def save_state(self, s: dict):
        cols = [
            "joy", "trust", "arousal", "fatigue", "grievance", "mood",
            "intimacy", "passion", "commitment", "attachment", "inner_state",
            "state_text", "name", "capabilities", "last_active",
            "proactive_count", "proactive_day",
        ]
        vals = []
        for c in cols:
            v = s.get(c)
            if c == "capabilities" and not isinstance(v, str):
                v = json.dumps(v, ensure_ascii=False)
            vals.append(v)
        sets = ", ".join(f"{c} = ?" for c in cols)
        self.db.execute(f"UPDATE state SET {sets} WHERE id = 1", vals)
        self.db.commit()

    def log_state(self, before: dict, after: dict, reason: str, evidence, clamped):
        self.db.execute(
            "INSERT INTO state_log (ts, before_json, after_json, reason, evidence, clamped) VALUES (?,?,?,?,?,?)",
            (
                now_iso(),
                json.dumps(before, ensure_ascii=False),
                json.dumps(after, ensure_ascii=False),
                reason or "",
                json.dumps(evidence or [], ensure_ascii=False),
                json.dumps(clamped or [], ensure_ascii=False),
            ),
        )
        self.db.commit()

    # ---------- 记忆 ----------
    def add_memory(self, kind, content, evidence, importance=0.5, tags=""):
        ts = now_iso()
        self.db.execute(
            """INSERT INTO memories (kind, content, evidence, importance, tags, created, last_seen)
               VALUES (?,?,?,?,?,?,?)""",
            (kind, content, evidence, importance, tags, ts, ts),
        )
        self.db.commit()

    def find_similar(self, kind: str, content: str, threshold: float = 0.55):
        """按字符二元组重叠率找相似记忆；fact/event/pattern 视为同一族。"""
        kinds = SAME_FAMILY if kind in SAME_FAMILY else (kind,)
        marks = ",".join("?" * len(kinds))
        a = _bigrams(content)
        if not a:
            return None

        best, best_score = None, 0.0
        rows = self.db.execute(
            f"SELECT * FROM memories WHERE kind IN ({marks})", kinds
        ).fetchall()
        for row in rows:
            b = _bigrams(row["content"])
            if not b:
                continue
            score = len(a & b) / min(len(a), len(b))
            if score > best_score:
                best, best_score = row, score
        return best if best_score >= threshold else None

    def bump_memory(self, mem_id: int, count: int, importance: float):
        self.db.execute(
            "UPDATE memories SET count = ?, importance = ?, last_seen = ? WHERE id = ?",
            (count, importance, now_iso(), mem_id),
        )
        self.db.commit()

    def all_memories(self):
        return self.db.execute("SELECT * FROM memories ORDER BY importance DESC").fetchall()

    def open_promises(self, limit: int = 8):
        """他答应过、但看起来还没兑现的（承诺类记忆）。"""
        rows = self.db.execute(
            "SELECT content, last_seen, created FROM memories "
            "WHERE kind = 'promise' ORDER BY last_seen DESC LIMIT ?", (limit,)
        ).fetchall()
        out = []
        for r in rows:
            try:
                t = datetime.fromisoformat(r["last_seen"] or r["created"])
                if not t.tzinfo:
                    t = t.astimezone()
                age = max(0, int((datetime.now(t.tzinfo) - t).total_seconds() // 86400))
            except (ValueError, TypeError):
                age = 0
            out.append({"content": r["content"], "age": age})
        return out

    # ---------- 账本 ----------
    def log_cost(self, model, in_tok, out_tok, purpose):
        cost = (in_tok * config.PRICE_IN + out_tok * config.PRICE_OUT) / 1e6
        self.db.execute(
            "INSERT INTO ledger (ts, model, in_tok, out_tok, cost, purpose) VALUES (?,?,?,?,?,?)",
            (now_iso(), model, in_tok, out_tok, cost, purpose),
        )
        self.db.commit()
        return cost

    def month_cost(self) -> float:
        row = self.db.execute(
            "SELECT COALESCE(SUM(cost),0) c FROM ledger WHERE substr(ts,1,7) = substr(?,1,7)",
            (now_iso(),),
        ).fetchone()
        return float(row["c"])

    # ---------- 摘要与日记 ----------
    def add_digest(self, kind: str, text: str, from_event=None, to_event=None):
        self.db.execute(
            "INSERT INTO digests (ts, kind, text, from_event, to_event) VALUES (?,?,?,?,?)",
            (now_iso(), kind, text, from_event, to_event),
        )
        self.db.commit()

    def recent_digests(self, kind: str, limit: int = 2):
        rows = self.db.execute(
            "SELECT * FROM digests WHERE kind = ? ORDER BY id DESC LIMIT ?", (kind, limit)
        ).fetchall()
        return list(reversed(rows))

    def last_digest_event(self) -> int:
        row = self.db.execute(
            "SELECT COALESCE(MAX(to_event), 0) m FROM digests WHERE kind = 'rolling'"
        ).fetchone()
        return int(row["m"] or 0)

    def events_since(self, event_id: int, limit: int = 200):
        return self.db.execute(
            "SELECT * FROM events WHERE id > ? ORDER BY id LIMIT ?", (event_id, limit)
        ).fetchall()

    def events_between(self, from_iso: str, to_iso: str):
        return self.db.execute(
            "SELECT * FROM events WHERE ts >= ? AND ts < ? ORDER BY id", (from_iso, to_iso)
        ).fetchall()

    def user_message_count(self) -> int:
        return int(self.db.execute(
            "SELECT COUNT(*) c FROM events WHERE role = 'user'"
        ).fetchone()["c"])

    # ---------- kv ----------
    def get_kv(self, k: str):
        row = self.db.execute("SELECT v FROM kv WHERE k = ?", (k,)).fetchone()
        return row["v"] if row else None

    def set_kv(self, k: str, v: str):
        self.db.execute(
            "INSERT INTO kv (k,v) VALUES (?,?) ON CONFLICT(k) DO UPDATE SET v = excluded.v",
            (k, v),
        )
        self.db.commit()
