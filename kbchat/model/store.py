"""The knowledge store: two tiers plus the vocabulary that joins them.

Tier 1 is `qa` - canonical questions, their written variants and one written
answer each. It is the deterministic path: a hit here is served verbatim, never
reworded, which is exactly what a no-LLM system needs in order to be
trustworthy.

Tier 2 is `chunk` - the app's own content, chunked by structure (one section of
one source), carrying the metadata the retriever filters on before it scores.

`lexicon` is the structured record tier the brief asks for: taught words, their
Persian gloss, level and module, answered by lookup rather than retrieval.

`turn` is the observability table: every request lands there with what was
retrieved and how long it took, which is what makes the evaluation honest.
"""

import json
import os
import sqlite3
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS chunk (
    chunk_id           TEXT PRIMARY KEY,
    source             TEXT NOT NULL,
    section            TEXT NOT NULL,
    app_module         TEXT NOT NULL,
    access_level       TEXT NOT NULL DEFAULT 'public',
    tags               TEXT NOT NULL DEFAULT '[]',
    version            TEXT NOT NULL DEFAULT '1',
    date               TEXT NOT NULL,
    lang               TEXT NOT NULL DEFAULT 'bi',
    priority           INTEGER NOT NULL DEFAULT 0,
    title              TEXT NOT NULL,
    question_variants  TEXT NOT NULL DEFAULT '[]',
    answer_template_id TEXT NOT NULL DEFAULT '',
    text               TEXT NOT NULL,
    tokens             TEXT NOT NULL,
    vector             TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS chunk_module ON chunk(app_module);
CREATE INDEX IF NOT EXISTS chunk_source ON chunk(source);

CREATE TABLE IF NOT EXISTS qa (
    faq_id        TEXT PRIMARY KEY,
    question      TEXT NOT NULL,
    variants      TEXT NOT NULL DEFAULT '[]',
    answer        TEXT NOT NULL,
    chunk_id      TEXT NOT NULL DEFAULT '',
    intent        TEXT NOT NULL DEFAULT 'lookup',
    app_module    TEXT NOT NULL DEFAULT 'general',
    access_level  TEXT NOT NULL DEFAULT 'public',
    tags          TEXT NOT NULL DEFAULT '[]',
    version       TEXT NOT NULL DEFAULT '1',
    date          TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS qa_module ON qa(app_module);

CREATE TABLE IF NOT EXISTS lexicon (
    term        TEXT PRIMARY KEY,
    gloss_fa    TEXT NOT NULL DEFAULT '',
    definition  TEXT NOT NULL DEFAULT '',
    example     TEXT NOT NULL DEFAULT '',
    module      TEXT NOT NULL DEFAULT 'vocabulary',
    level       TEXT NOT NULL DEFAULT '',
    chunk_id    TEXT NOT NULL DEFAULT '',
    tags        TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS synonym (
    term       TEXT PRIMARY KEY,
    expansions TEXT NOT NULL
);

-- The senses of a taught word, in the order the word card shows them: the
-- sense the lesson teaches first, then the ones that can be confused with it.
-- Kept apart from `lexicon` because a word has one lesson entry and several
-- meanings, and a learner asking "what does right mean" deserves to see that.
CREATE TABLE IF NOT EXISTS sense (
    term       TEXT NOT NULL,
    position   INTEGER NOT NULL,
    pos        TEXT NOT NULL DEFAULT '',
    definition TEXT NOT NULL DEFAULT '',
    fa         TEXT NOT NULL DEFAULT '',
    example    TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (term, position)
);

-- What the register guide says about one expression: the registers that use it
-- and the ones that avoid it, with the guide's own wording. This is what lets
-- "is gonna formal" be answered from a written rule instead of a guess.
CREATE TABLE IF NOT EXISTS register_hint (
    term      TEXT PRIMARY KEY,
    registers TEXT NOT NULL DEFAULT '[]',
    avoided   TEXT NOT NULL DEFAULT '[]',
    note      TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS session (
    session_id TEXT PRIMARY KEY,
    slots      TEXT NOT NULL DEFAULT '{}',
    updated    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS turn (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  TEXT NOT NULL,
    ts          TEXT NOT NULL,
    query       TEXT NOT NULL,
    normalized  TEXT NOT NULL,
    intent      TEXT NOT NULL,
    route       TEXT NOT NULL,
    answer_ids  TEXT NOT NULL DEFAULT '[]',
    confidence  REAL NOT NULL DEFAULT 0,
    fallback    INTEGER NOT NULL DEFAULT 0,
    latency_ms  REAL NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS turn_session ON turn(session_id);
"""


def utcnow() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass
class Chunk:
    chunk_id: str
    source: str
    section: str
    title: str
    text: str
    app_module: str = "general"
    access_level: str = "public"
    tags: list = field(default_factory=list)
    version: str = "1"
    date: str = ""
    lang: str = "bi"
    priority: int = 0
    question_variants: list = field(default_factory=list)
    answer_template_id: str = ""
    tokens: list = field(default_factory=list)
    vector: dict = field(default_factory=dict)

    def row(self) -> tuple:
        return (
            self.chunk_id, self.source, self.section, self.app_module,
            self.access_level, json.dumps(self.tags, ensure_ascii=False),
            self.version, self.date or utcnow(), self.lang, self.priority,
            self.title,
            json.dumps(self.question_variants, ensure_ascii=False),
            self.answer_template_id, self.text,
            " ".join(self.tokens),
            json.dumps({str(k): v for k, v in self.vector.items()}),
        )


class Store:
    """A SQLite file that is the whole knowledge base."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        # One connection *per thread*. A single shared connection failed the
        # moment the HTTP channel answered on a worker thread
        # ("SQLite objects created in a thread can only be used in that same
        # thread"), and check_same_thread=False alone then failed with
        # "bad parameter or other API misuse" under two concurrent requests.
        # SQLite itself serialises writers across connections; the module does
        # not have to.
        self._local = threading.local()
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    # ------------------------------------------------------------ connection
    def _db(self) -> sqlite3.Connection:
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(str(self.path), check_same_thread=False,
                                   timeout=10)
            conn.row_factory = sqlite3.Row
            self._local.conn = conn
        return conn

    @property
    def conn(self) -> sqlite3.Connection:
        return self._db()

    # ---------------------------------------------------------------- build
    def reset(self) -> None:
        for table in ("chunk", "qa", "lexicon", "sense", "register_hint",
                      "synonym", "session", "turn", "meta"):
            self.conn.execute(f"DELETE FROM {table}")
        self.conn.commit()

    def add_chunk(self, chunk: Chunk) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO chunk VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            chunk.row())

    def add_qa(self, *, faq_id: str, question: str, answer: str,
               variants: list | None = None, chunk_id: str = "",
               intent: str = "lookup", app_module: str = "general",
               access_level: str = "public", tags: list | None = None,
               version: str = "1", date: str = "") -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO qa VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (faq_id, question, json.dumps(variants or [], ensure_ascii=False),
             answer, chunk_id, intent, app_module, access_level,
             json.dumps(tags or [], ensure_ascii=False), version,
             date or utcnow()))

    def add_lexicon(self, term: str, gloss_fa: str = "", definition: str = "",
                    example: str = "", module: str = "vocabulary",
                    level: str = "", chunk_id: str = "",
                    tags: list | None = None) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO lexicon VALUES (?,?,?,?,?,?,?,?)",
            (term, gloss_fa, definition, example, module, level, chunk_id,
             json.dumps(tags or [], ensure_ascii=False)))

    def add_sense(self, term: str, position: int, *, pos: str = "",
                  definition: str = "", fa: str = "", example: str = "") -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO sense VALUES (?,?,?,?,?,?)",
            (term, position, pos, definition, fa, example))

    def add_register_hint(self, term: str, *, registers: list,
                          avoided: list, note: str) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO register_hint VALUES (?,?,?,?)",
            (term, json.dumps(registers, ensure_ascii=False),
             json.dumps(avoided, ensure_ascii=False), note))

    def add_synonym(self, term: str, expansions: list) -> None:
        self.conn.execute("INSERT OR REPLACE INTO synonym VALUES (?,?)",
                          (term, json.dumps(expansions, ensure_ascii=False)))

    def set_meta(self, key: str, value) -> None:
        self.conn.execute("INSERT OR REPLACE INTO meta VALUES (?,?)",
                          (key, json.dumps(value, ensure_ascii=False)))

    def get_meta(self, key: str, default=None):
        row = self.conn.execute("SELECT value FROM meta WHERE key = ?",
                                (key,)).fetchone()
        return json.loads(row["value"]) if row else default

    def commit(self) -> None:
        self.conn.commit()

    # ----------------------------------------------------------------- read
    def chunks(self) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM chunk ORDER BY chunk_id").fetchall()
        out = []
        for row in rows:
            item = dict(row)
            item["tags"] = json.loads(item["tags"] or "[]")
            item["question_variants"] = json.loads(item["question_variants"] or "[]")
            item["vector"] = {int(k): float(v)
                              for k, v in json.loads(item["vector"] or "{}").items()}
            item["tokens"] = [t for t in (item["tokens"] or "").split(" ") if t]
            out.append(item)
        return out

    def qas(self) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM qa ORDER BY faq_id").fetchall()
        out = []
        for row in rows:
            item = dict(row)
            item["variants"] = json.loads(item["variants"] or "[]")
            item["tags"] = json.loads(item["tags"] or "[]")
            out.append(item)
        return out

    def lexicon_rows(self) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM lexicon ORDER BY term").fetchall()
        out = []
        for row in rows:
            item = dict(row)
            item["tags"] = json.loads(item["tags"] or "[]")
            out.append(item)
        return out

    def sense_map(self) -> dict[str, list[dict]]:
        out: dict[str, list[dict]] = {}
        rows = self.conn.execute(
            "SELECT * FROM sense ORDER BY term, position").fetchall()
        for row in rows:
            out.setdefault(row["term"], []).append(dict(row))
        return out

    def register_hints(self) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for row in self.conn.execute("SELECT * FROM register_hint ORDER BY term"):
            out[row["term"]] = {
                "term": row["term"],
                "registers": json.loads(row["registers"] or "[]"),
                "avoided": json.loads(row["avoided"] or "[]"),
                "note": row["note"],
            }
        return out

    def synonyms(self) -> dict[str, list[str]]:
        return {row["term"]: json.loads(row["expansions"])
                for row in self.conn.execute("SELECT * FROM synonym")}

    def counts(self) -> dict[str, int]:
        return {table: self.conn.execute(
            f"SELECT COUNT(*) AS n FROM {table}").fetchone()["n"]
                        for table in ("chunk", "qa", "lexicon", "sense", "register_hint",
                          "synonym", "turn")
        }

    # -------------------------------------------------------------- session
    def session_slots(self, session_id: str) -> dict:
        row = self.conn.execute("SELECT slots FROM session WHERE session_id = ?",
                                (session_id,)).fetchone()
        return json.loads(row["slots"]) if row else {}

    def save_session(self, session_id: str, slots: dict) -> None:
        self.conn.execute("INSERT OR REPLACE INTO session VALUES (?,?,?)",
                          (session_id, json.dumps(slots, ensure_ascii=False),
                           utcnow()))

    def log_turn(self, *, session_id: str, query: str, normalized: str,
                 intent: str, route: str, answer_ids: list, confidence: float,
                 fallback: bool, latency_ms: float) -> None:
        self.conn.execute(
            "INSERT INTO turn (session_id, ts, query, normalized, intent, route,"
            " answer_ids, confidence, fallback, latency_ms)"
            " VALUES (?,?,?,?,?,?,?,?,?,?)",
            (session_id, utcnow(), query, normalized, intent, route,
             json.dumps(answer_ids, ensure_ascii=False), float(confidence),
             1 if fallback else 0, float(latency_ms)))
        self.conn.commit()

    def recent_turns(self, session_id: str, limit: int = 5) -> list[dict]:
        rows = self.conn.execute(
            "SELECT * FROM turn WHERE session_id = ? ORDER BY id DESC LIMIT ?",
            (session_id, limit)).fetchall()
        return [dict(row) for row in reversed(rows)]


def open_store(path: str | Path) -> Store:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return Store(path)


def exists(path: str | Path) -> bool:
    return os.path.exists(path) and os.path.getsize(path) > 0
