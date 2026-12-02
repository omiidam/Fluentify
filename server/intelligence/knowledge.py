"""Versioned knowledge index and hybrid retrieval.

SQLite is the project's authoritative store, so the index lives there too.
There is no PostgreSQL/pgvector in this deployment; the spec's semantic vector
search is implemented with a deterministic hashed token vector stored beside a
real FTS5 index, and the two rankings are fused (reciprocal-rank fusion). That
keeps retrieval local, explainable and cheap, and avoids a new service.

Only approved, non-secret documents are indexed: backend documentation and the
educational JSON that already ships with Fluentify. Source IDs are preserved so
every answer can cite the record it used.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

from .. import config, db
from ..auth import iso

ROOT = config.ROOT
KNOWLEDGE_DIR = ROOT / "docs" / "backend"
DOCS = [KNOWLEDGE_DIR / "README.md", KNOWLEDGE_DIR / "intelligence.md"]
VECTOR_DIMS = 128
MAX_CHUNK = 1800

WORD_RE = re.compile(r"[A-Za-z\u0600-\u06FF][A-Za-z\u0600-\u06FF0-9'-]{1,}")
DISALLOWED_RE = re.compile(r"(api[_-]?key|secret|password|token)\s*[:=]\s*[^\s,;]+", re.I)


def _clean(text: str) -> str:
    text = DISALLOWED_RE.sub(r"\1: [removed]", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _vector(text: str) -> list[float]:
    vec = [0.0] * VECTOR_DIMS
    for token in WORD_RE.findall(text.lower()):
        if len(token) < 3:
            continue
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        bucket = int.from_bytes(digest[:4], "big") % VECTOR_DIMS
        vec[bucket] += 1.0 if digest[4] % 2 else -1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


def _chunks(markdown: str, size: int = MAX_CHUNK) -> list[tuple[str, str]]:
    """Split at headings, then paragraphs, never mid-sentence if avoidable."""
    sections = re.split(r"\n(?=#{1,3} )", markdown)
    out: list[tuple[str, str]] = []
    for section in sections:
        heading = ""
        first = section.strip().splitlines()[0] if section.strip() else ""
        if first.startswith("#"):
            heading = first.lstrip("#").strip()
        paragraphs = [p.strip() for p in section.split("\n\n") if p.strip()]
        buffer = ""
        for paragraph in paragraphs:
            if buffer and len(buffer) + len(paragraph) + 2 > size:
                out.append((heading, buffer.strip()))
                buffer = ""
            buffer += ("\n\n" if buffer else "") + paragraph
        if buffer.strip():
            out.append((heading, buffer.strip()))
    return [(h, c) for h, c in out if len(c) >= 40]


def _json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _add(docs: list[dict], *, domain, title, content, source, topic="",
         levels=None, audience="all", language="en", review="approved"):
    content = _clean(content)
    if len(content) < 30:
        return
    docs.append({"domain": domain, "title": title[:180], "content": content[:6000],
                 "source": source, "topic": topic[:120],
                 "levels": levels or [], "audience": audience,
                 "language": language, "review": review})


def _application_docs(docs: list[dict]) -> None:
    for path in DOCS:
        if not path.is_file():
            continue
        text = _clean(path.read_text(encoding="utf-8"))
        for index, (heading, chunk) in enumerate(_chunks(text)):
            _add(docs, domain="application",
                 title=(heading or path.stem) + (f" [{index + 1}]" if index else ""),
                 content=chunk, source=str(path.relative_to(ROOT)),
                 topic=heading, levels=[], audience="all", review="approved")


def _educational_docs(docs: list[dict]) -> None:
    phrases = _json(ROOT / "phrases.json").get("topics", {})
    for key, topic in phrases.items():
        if not isinstance(topic, dict):
            continue
        lines = [str(topic.get("title", {}).get("en") or key)]
        lines += [f"- {p.get('en')} — {p.get('fa')}" for p in topic.get("phrases", [])
                  if isinstance(p, dict)]
        _add(docs, domain="educational", title=f"Phrases: {topic.get('title', {}).get('en') or key}",
             content="\n".join(lines), source="phrases.json", topic=key, audience="all")
    grammar = _json(ROOT / "grammar.json").get("topics", {})
    for key, topic in grammar.items():
        if not isinstance(topic, dict):
            continue
        parts = [str(topic.get("title", {}).get("en") or key)]
        for field in ("structure", "explain", "examples"):
            for item in topic.get(field, []) if isinstance(topic.get(field), list) else []:
                if isinstance(item, dict):
                    parts.append(f"{item.get('en', '')} — {item.get('fa', '')}")
        _add(docs, domain="educational",
             title=f"Grammar: {topic.get('title', {}).get('en') or key}",
             content="\n".join(parts), source="grammar.json", topic=key)
    senses = _json(ROOT / "senses.json").get("words", {})
    for index, (word, entry) in enumerate(senses.items()):
        if index >= 800 or not isinstance(entry, dict):
            continue
        lines = [word]
        for sense in entry.get("senses", []):
            if isinstance(sense, (list, tuple)) and len(sense) >= 3:
                lines.append(f"{sense[0]}: {sense[1]} — {sense[2]}")
        _add(docs, domain="educational", title=f"Word: {word}",
             content="\n".join(lines), source="senses.json", topic=word)
    level = _json(ROOT / "level_test.json")
    if level:
        rubric_parts = [str(level.get("title", {}).get("en") or "CEFR level test")]
        for band in level.get("bands", []):
            if isinstance(band, dict):
                rubric_parts.append(f"{band.get('label')}: "
                                    f"{(band.get('can') or {}).get('en', '')}")
        for skill in level.get("skills", []):
            if isinstance(skill, dict):
                rubric_parts.append(f"{skill.get('title', {}).get('en')}: "
                                    f"{(skill.get('blurb') or {}).get('en', '')}")
        if level.get("method"):
            rubric_parts.append("Method: " + json.dumps(level["method"], ensure_ascii=False))
        _add(docs, domain="educational", title="CEFR descriptors and assessment blueprint",
             content="\n".join(rubric_parts), source="level_test.json",
             topic="cefr")
        if level.get("rubric"):
            _add(docs, domain="educational", title="Approved assessment scoring rubric",
                 content=json.dumps(level["rubric"], ensure_ascii=False)[:6000],
                 source="level_test.json", topic="assessment rubric")
        if level.get("writingScale"):
            _add(docs, domain="educational", title="Approved writing scale",
                 content=json.dumps(level["writingScale"], ensure_ascii=False)[:6000],
                 source="level_test.json", topic="writing rubric")
    reading = _json(ROOT / "reading.json")
    if reading:
        _add(docs, domain="educational", title="Reading strategies",
             content=json.dumps(reading.get("strategies", {}), ensure_ascii=False)[:6000],
             source="reading.json", topic="reading")


def _business_docs(docs: list[dict]) -> None:
    _add(docs, domain="business", title="Subscriptions and account states",
         content=(
             "Fluentify accounts have one authoritative state: active, unverified, suspended, "
             "disabled or deleted. A subscription record has a plan, a status (active, trialing, "
             "past_due, canceled, none) and an authoritative current_period_end timestamp. "
             "A paid entitlement requires plan != free and status active or trialing. "
             "Prices, refunds and cancellation policy are configured by the operator; the "
             "database does not invent them. Live balances always come from backend records, "
             "never from the model."),
         source="docs/backend/intelligence.md", topic="subscriptions")
    _add(docs, domain="business", title="Administrative permissions",
         content=(
             "Roles: superadmin, operations, support, content, release, analyst. Permissions are "
             "checked on the server for every route. Analysts are read-only. Support may read "
             "accounts and revoke sessions but not publish configuration. Content managers "
             "publish content packages. Release managers publish app releases. Only superadmin "
             "may manage administrators or delete accounts. Sensitive AI actions require a "
             "prepared preview and explicit human confirmation."),
         source="docs/backend/intelligence.md", topic="permissions")


def _code_docs(docs: list[dict]) -> None:
    """Index code structure (names, signatures, routes), never env values or
    secrets. This is what lets Developer Intelligence locate a module without
    sending the repository to the model."""
    paths = list((ROOT / "server").glob("*.py")) + [ROOT / "webapp.py"]
    paths += [ROOT / "web" / "cloud" / "cloud.js"]
    paths += list((ROOT / "android" / "app" / "src" / "main" / "java").rglob("*.kt"))
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        if len(text) > 400_000:
            continue
        symbols = []
        for line in text.splitlines():
            stripped = line.strip()
            if re.match(r"(async )?(def |class )", stripped) or re.match(
                    r"(private |internal |public |override )?(fun |class |object )", stripped):
                symbols.append(stripped.split("{")[0][:160])
            elif re.match(r"if path (==|.startswith)|re\.fullmatch|@router\.", stripped):
                symbols.append(stripped[:160])
        if not symbols:
            continue
        source = str(path.relative_to(ROOT))
        _add(docs, domain="code", title="Code map: " + source,
             content=source + "\n" + "\n".join(symbols[:120]),
             source=source, topic="code structure")
    _add(docs, domain="code", title="Fluentify codebase map",
         content=(
             "webapp.py is the stdlib HTTP server and page shell; web/cloud/cloud.js is the only "
             "client API layer; server/api.py routes /api/v1; server/auth.py owns accounts and "
             "sessions; server/admin.py owns admin roles, users and audit; server/appdata.py "
             "owns config, flags, releases and content packages; server/sync.py owns progress "
             "sync; server/intelligence/ is this AI layer. Android: MainActivity.kt hosts the "
             "WebView and AndroidSecure bridge; SecureStore.kt wraps Keystore AES-GCM. "
             "Tests: tests/test_server.py. Docs: docs/backend/."),
         source="docs/backend/intelligence.md", topic="architecture")


def build_index(force: bool = False) -> dict:
    with db.db() as conn:
        count = conn.execute("SELECT COUNT(*) AS n FROM knowledge_docs").fetchone()["n"]
    if count and not force:
        return {"indexed": count, "rebuilt": False}
    docs: list[dict] = []
    _application_docs(docs)
    _educational_docs(docs)
    _business_docs(docs)
    _code_docs(docs)
    now = iso()
    with db.db() as conn:
        conn.execute("DELETE FROM knowledge_docs")
        conn.execute("DELETE FROM knowledge_fts")
        for doc in docs:
            digest = hashlib.sha256((doc["title"] + doc["content"]).encode()).hexdigest()
            doc_id = "k_" + hashlib.sha256(
                (doc["source"] + "|" + doc["title"]).encode()).hexdigest()[:24]
            conn.execute(
                "INSERT OR REPLACE INTO knowledge_docs(id, domain, title, topic, levels,"
                " audience, language, source, source_version, review_status,"
                " publication_status, content, content_hash, vector, updated_at)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (doc_id, doc["domain"], doc["title"], doc["topic"],
                 json.dumps(doc["levels"]), doc["audience"], doc["language"],
                 doc["source"], digest[:12], doc["review"], "published",
                 doc["content"], digest, json.dumps(_vector(doc["title"] + " " + doc["content"])),
                 now))
            conn.execute("INSERT INTO knowledge_fts(doc_id, title, content) VALUES (?,?,?)",
                         (doc_id, doc["title"], doc["content"]))
    return {"indexed": len(docs), "rebuilt": True}


STOP = {"a", "an", "and", "are", "as", "at", "be", "by", "do", "does",
        "for", "from", "how", "i", "in", "is", "it", "me", "my", "of",
        "on", "or", "please", "the", "this", "to", "use", "what", "when",
        "where", "which", "who", "why", "with", "you", "your"}


def _terms(text: str) -> list[str]:
    return [t.lower() for t in WORD_RE.findall(text or "") if len(t) >= 2]


def _fts_query(text: str) -> str:
    tokens = _terms(text)
    significant = [t for t in tokens if t not in STOP]
    tokens = (significant or tokens)[:20]
    return " OR ".join('"' + t.replace('"', "") + '"' for t in tokens)


def search(query: str, *, domain: str | None = None, audience: str = "adult",
           limit: int = 5, context_chars: int | None = None) -> list[dict]:
    query = (query or "").strip()[:500]
    if not query:
        return []
    build_index()
    fts = _fts_query(query)
    rows: list = []
    with db.db() as conn:
        if fts:
            try:
                sql = ("SELECT d.*, bm25(knowledge_fts) AS rank FROM knowledge_fts"
                       " JOIN knowledge_docs d ON d.id = knowledge_fts.doc_id"
                       " WHERE knowledge_fts MATCH ? AND d.publication_status='published'")
                params: list = [fts]
                if domain:
                    sql += " AND d.domain=?"
                    params.append(domain)
                sql += " ORDER BY rank LIMIT 40"
                rows = conn.execute(sql, params).fetchall()
            except Exception:
                rows = []
        if not rows:
            like = "%" + query[:80] + "%"
            sql = ("SELECT *, 0 AS rank FROM knowledge_docs WHERE publication_status='published'"
                   " AND (title LIKE ? OR content LIKE ?)")
            params = [like, like]
            if domain:
                sql += " AND domain=?"
                params.append(domain)
            rows = conn.execute(sql + " LIMIT 40", params).fetchall()
    qvec = _vector(query)
    qterms = set(_terms(query)) - STOP
    qsig = " ".join(t for t in _terms(query) if t not in STOP)
    qphrase = " ".join(query.lower().split())
    candidates: dict[str, dict] = {}
    for row in rows:
        if row["audience"] not in ("all", audience):
            continue
        try:
            dvec = json.loads(row["vector"] or "[]")
        except ValueError:
            dvec = []
        cosine = sum(a * b for a, b in zip(qvec, dvec)) if dvec else 0.0
        lexical = 1.0 / (1.0 + max(0.0, float(row["rank"] or 0)))
        title_hit = 1.0 if qphrase in row["title"].lower() else 0.0
        doc_terms = set(_terms(row["content"])) | set(_terms(row["title"]))
        coverage = len(qterms & doc_terms) / len(qterms) if qterms else 0.0
        title_terms = set(_terms(row["title"]))
        title_overlap = len(qterms & title_terms) / len(qterms) if qterms else 0.0
        title_exact = 1.0 if qterms and qterms == title_terms else 0.0
        title_phrase = 1.0 if qsig and qsig in row["title"].lower() else 0.0
        specificity = 1.0 / (1.0 + len(title_terms - qterms))
        phrase = 1.0 if qphrase and qphrase in (row["title"] + " " + row["content"]).lower() else 0.0
        candidates[row["id"]] = {
            "id": row["id"], "domain": row["domain"], "title": row["title"],
            "topic": row["topic"], "source": row["source"],
            "levels": json.loads(row["levels"] or "[]"),
            "audience": row["audience"], "version": row["source_version"],
            "content": row["content"][:context_chars or config.AI_CONTEXT_CHARS],
            "lexical": lexical, "cosine": max(0.0, cosine), "title_hit": title_hit,
            "coverage": coverage, "title_overlap": title_overlap,
            "title_exact": title_exact, "title_phrase": title_phrase,
            "specificity": specificity, "phrase": phrase,
        }
    # Deterministic fusion: an exact title/query match wins over a longer
    # related title, while incidental one-word matches are de-emphasised.
    ranked = sorted(candidates.values(), key=lambda d: (
        0.18 * d["lexical"] + 0.08 * d["cosine"] + 0.05 * d["title_hit"]
        + 0.15 * d["coverage"] + 0.12 * d["title_overlap"]
        + 0.10 * d["title_exact"] + 0.14 * d["title_phrase"]
        + 0.13 * d["specificity"] + 0.05 * d["phrase"]), reverse=True)
    for item in ranked:
        item["score"] = round(0.18 * item.pop("lexical") + 0.08 * item.pop("cosine")
                              + 0.05 * item.pop("title_hit") + 0.15 * item.pop("coverage")
                              + 0.12 * item.pop("title_overlap")
                              + 0.10 * item.pop("title_exact")
                              + 0.14 * item.pop("title_phrase")
                              + 0.13 * item.pop("specificity")
                              + 0.05 * item.pop("phrase"), 4)
    return ranked[:max(1, min(limit, 10))]


def lookup_grammar(query: str) -> dict | None:
    """Exact local grammar topic; no model needed for a rule lookup."""
    terms = set(_terms(query)) - STOP
    if not terms:
        return None
    topics = _json(ROOT / "grammar.json").get("topics", {})
    best = None
    best_score = 0.0
    for key, topic in topics.items():
        if not isinstance(topic, dict):
            continue
        title = str((topic.get("title") or {}).get("en") or key)
        title_terms = set(_terms(title))
        keywords = set()
        for value in (topic.get("keywords") or {}).values():
            if isinstance(value, list):
                keywords |= set(_terms(" ".join(str(v) for v in value)))
        overlap = len(terms & (title_terms | keywords))
        if not overlap:
            continue
        phrase = " ".join(t for t in _terms(query) if t not in STOP)
        score = overlap / len(terms)
        if phrase and phrase in title.lower():
            score += 1.0
        # At least half of the significant question words must match the topic;
        # one incidental shared word is not a grammar answer.
        if score < 0.5:
            continue
        if score > best_score:
            best, best_score = (key, topic), score
    return best[1] if best else None


def lookup_word(word: str) -> dict | None:
    word = " ".join((word or "").lower().split())[:80]
    if not word:
        return None
    data = _json(ROOT / "senses.json").get("words", {})
    entry = data.get(word)
    if not entry:
        for key in data:
            if key.lower() == word:
                entry = data[key]
                word = key
                break
    if not entry:
        return None
    senses = []
    for sense in entry.get("senses", []):
        if isinstance(sense, (list, tuple)) and len(sense) >= 3:
            senses.append({"kind": sense[0], "definition": sense[1],
                           "persian": sense[2], "note": sense[3] if len(sense) > 3 else ""})
    return {"word": word, "senses": senses, "primary": entry.get("primary", 0),
            "source": "senses.json"}


def stats() -> dict:
    build_index()
    with db.db() as conn:
        rows = conn.execute(
            "SELECT domain, COUNT(*) AS n FROM knowledge_docs GROUP BY domain").fetchall()
    return {row["domain"]: row["n"] for row in rows}
