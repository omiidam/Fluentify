#!/usr/bin/env python3
"""Build the knowledge base from Fluentify's own data files.

    python3 -m kbchat.ingest [--out PATH] [--encoder hashing]

Nothing is fetched and nothing is generated: every chunk is a section of a file
that already ships with the app, and every canonical question is either a
written FAQ entry in `data/app_faq.json` or a question the app already answers
("what are the colors", "simple present", "travel sentences"). That is what
makes the corpus the *app's* domain rather than a generic one.

Chunking follows the brief's rules: structure-aware (one section, one chunk),
headings and Q/A pairs kept intact, and per-chunk metadata for filtering.
"""

import argparse
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path

from .model.embed import load_encoder
from .model.store import Chunk, open_store
from .text import normalize, terms

ROOT = Path(__file__).resolve().parent.parent          # the Fluentify project
DATA = Path(__file__).resolve().parent / "data"
DEFAULT_OUT = Path(__file__).resolve().parent / "out" / "fluentify_kb.sqlite3"
VERSION = "1.0"
TODAY = date.today().isoformat()
BUILT = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
MAX_LISTING = 14


# --------------------------------------------------------------------- utils
def _read(name: str):
    """A data file, or an empty shape when the app does not ship it."""
    path = ROOT / name
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def _pair(item) -> str:
    """One bilingual record as two lines: English, then Persian."""
    if item is None:
        return ""
    if isinstance(item, str):
        return item.strip()
    if isinstance(item, dict):
        en = str(item.get("en") or "").strip()
        fa = str(item.get("fa") or "").strip()
        note = str(item.get("note") or item.get("why") or "").strip()
        lines = [en] if en else []
        if fa:
            lines.append(fa)
        if note:
            lines.append(f"({note})")
        return "\n".join(lines)
    if isinstance(item, (list, tuple)):
        return _pair(item[0]) if item else ""
    return str(item)


def _block(label: str, items, limit: int = 4) -> str:
    rows = [row for row in (_pair(item) for item in (items or [])[:limit]) if row]
    if not rows:
        return ""
    return "\n".join([label + ":"] + [f"- {row}" for row in rows])


def _flatten(item) -> str:
    """Any shape of 'pair' record as one readable line."""
    if isinstance(item, dict):
        return " · ".join(str(value) for value in item.values()
                          if isinstance(value, (str, int, float)) and str(value).strip())
    if isinstance(item, (list, tuple)):
        return " · ".join(str(value) for value in item if str(value).strip())
    return str(item or "").strip()


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")[:48] or "entry"


def _chunk(store, encoder, *, chunk_id: str, source: str, section: str,
           title: str, text: str, module: str, tags=(), variants=(),
           priority: int = 0, lang: str = "bi",
           template: str = "answer.chunk") -> str:
    # A source that repeats an id must not overwrite the first chunk: the build
    # is deterministic, and "last one wins" silently changed an answer.
    if store.conn.execute("SELECT 1 FROM chunk WHERE chunk_id = ?",
                          (chunk_id,)).fetchone():
        return chunk_id
    text = (text or "").strip()
    searchable = " ".join([title, text, *variants])
    store.add_chunk(Chunk(
        chunk_id=chunk_id, source=source, section=section, title=title,
        text=text, app_module=module, tags=list(tags), version=VERSION,
        date=TODAY, lang=lang, priority=priority,
        question_variants=list(variants), answer_template_id=template,
        tokens=terms(searchable), vector=encoder.embed(searchable)))
    return chunk_id


def _qa(store, *, faq_id: str, question: str, answer: str, chunk_id: str,
        intent: str, module: str, variants=(), tags=()) -> str:
    if store.conn.execute("SELECT 1 FROM qa WHERE faq_id = ?",
                          (faq_id,)).fetchone():
        return faq_id
    store.add_qa(faq_id=faq_id, question=question, answer=answer.strip(),
                 chunk_id=chunk_id, intent=intent, app_module=module,
                 variants=list(variants), tags=list(tags), version=VERSION,
                 date=TODAY)
    return faq_id


# ------------------------------------------------------------------ builders
def build_grammar(store, encoder) -> None:
    topics = _read("grammar.json").get("topics") or {}
    for topic_id, topic in sorted(topics.items()):
        title = topic.get("title") or {}
        title_en = title.get("en") or topic_id.replace("_", " ")
        title_fa = title.get("fa") or ""
        level = topic.get("level") or ""
        keywords = topic.get("keywords") or {}
        variants = [*(keywords.get("en") or []), *(keywords.get("fa") or [])]
        heading = f"{title_en} · {title_fa}" if title_fa else title_en
        text = "\n".join(part for part in (
            f"Level {level}" if level else "",
            _block("Structure", topic.get("structure"), 4),
            _block("Explanation", topic.get("explain"), 2),
            _block("Function", topic.get("function"), 2),
            _block("Examples", topic.get("examples"), 3),
            f"Tip: {_pair(topic.get('tip'))}" if topic.get("tip") else "",
        ) if part)
        chunk_id = _chunk(store, encoder, chunk_id=f"grammar:{topic_id}",
                          source="grammar.json", section=topic_id,
                          title=heading, text=text, module="grammar",
                          tags=["grammar", level], variants=variants,
                          priority=2)
        answer = "\n".join(part for part in (
            heading + (f" ({level})" if level else ""),
            _block("Structure", topic.get("structure"), 1),
            _block("Explanation", topic.get("explain"), 1),
        ) if part)
        _qa(store, faq_id=f"q:grammar:{topic_id}", question=title_en,
            answer=answer, chunk_id=chunk_id, intent="grammar",
            module="grammar", tags=["grammar", level],
            variants=[*variants, f"{title_en} lesson", f"{title_en} grammar",
                      f"{title_en} tense"])


def build_phrases(store, encoder) -> None:
    topics = _read("phrases.json").get("topics") or {}
    for topic_id, topic in sorted(topics.items()):
        title = topic.get("title") or {}
        title_en = title.get("en") or topic_id
        title_fa = title.get("fa") or ""
        level = topic.get("level") or ""
        keywords = topic.get("keywords") or {}
        variants = [*(keywords.get("en") or []), *(keywords.get("fa") or [])]
        phrases = topic.get("phrases") or []
        shown = [_pair(phrase) for phrase in phrases[:8]]
        text = "\n".join(part for part in (
            f"Level {level}" if level else "",
            f"{len(phrases)} sentences",
            "\n".join(f"- {row}" for row in shown if row),
        ) if part)
        heading = f"{title_en} · {title_fa}" if title_fa else title_en
        chunk_id = _chunk(store, encoder, chunk_id=f"phrases:{topic_id}",
                          source="phrases.json", section=topic_id,
                          title=heading, text=text, module="phrases",
                          tags=["phrases", level], variants=variants)
        answer = "\n".join(part for part in (
            heading + (f" ({level})" if level else ""),
            f"{len(phrases)} ready-to-use sentences. First three:",
            "\n".join(f"- {row}" for row in shown[:3] if row),
        ) if part)
        _qa(store, faq_id=f"q:phrases:{topic_id}", question=title_en,
            answer=answer, chunk_id=chunk_id, intent="phrases",
            module="phrases", tags=["phrases", level],
            variants=[*variants, f"{title_en} phrases", f"{title_en} sentences"])


def build_vocabulary(store, encoder) -> None:
    """Domains become chunks; the taught words become lexicon rows."""
    domains = _read("glossary.json").get("domains") or {}
    taught = (_read("vocab_use.json").get("words") or {})
    senses = (_read("senses.json").get("words") or {})
    examples = (_read("vocab_examples.json").get("words") or {})

    lexicon: dict[str, dict] = {}
    for word, record in sorted(taught.items()):
        if "/" in word:
            continue
        sense = senses.get(word) or {}
        primary = sense.get("primary", 0) or 0
        rows = sense.get("senses") or []
        definition = ""
        if 0 <= primary < len(rows):
            row = rows[primary]
            definition = str(row[1]) if len(row) > 1 else ""
        sample = examples.get(word) or {}
        first = (sample.get("examples") or [{}])[0]
        lexicon[word] = {
            "gloss": record.get("fa") or first.get("fa") or "",
            "definition": definition,
            "example": str(first.get("en") or ""),
            "level": record.get("level") or sample.get("level") or "",
            "chunk": "",
            "domains": record.get("domains") or [],
        }

    for domain_id, domain in sorted(domains.items()):
        if not isinstance(domain, dict):      # "_groups" is panel layout, not a domain
            continue
        words = domain.get("words") or []
        label = domain.get("label") or {}
        list_label = domain.get("list_label") or label
        label_en = label.get("en") or domain_id
        label_fa = label.get("fa") or ""
        list_en = list_label.get("en") or label_en
        list_fa = list_label.get("fa") or label_fa
        level = domain.get("level") or ""
        keywords = domain.get("keywords") or {}
        variants = [*(keywords.get("en") or []), *(keywords.get("fa") or [])]
        rows = [f"- {word[0]} — {word[1] if len(word) > 1 else ''}" for word in words[:MAX_LISTING]]
        more = len(words) - len(rows)
        if more > 0:
            rows.append(f"- … and {more} more")
        text = "\n".join(part for part in (
            f"{list_en} · {len(words)} words" + (f" · {level}" if level else ""),
            "\n".join(rows),
        ) if part)
        heading = f"{list_en} · {list_fa}" if list_fa else list_en
        chunk_id = _chunk(store, encoder, chunk_id=f"vocab:{domain_id}",
                          source="glossary.json", section=domain_id,
                          title=heading, text=text, module="vocabulary",
                          tags=["vocabulary", domain_id, level],
                          variants=variants, priority=1)
        for word in words:
            term = str(word[0]).strip()
            key = term.lower()
            if key in lexicon:
                lexicon[key]["chunk"] = lexicon[key]["chunk"] or chunk_id
                continue
            lexicon[key] = {"gloss": word[1] if len(word) > 1 else "",
                            "definition": "", "example": "", "level": level,
                            "chunk": chunk_id, "domains": [domain_id]}
        answer = "\n".join(part for part in (
            heading + (f" ({len(words)} words)" if words else ""),
            "\n".join(f"- {word[0]} — {word[1] if len(word) > 1 else ''}"
                      for word in words[:8]),
            f"… and {len(words) - 8} more." if len(words) > 8 else "",
        ) if part)
        _qa(store, faq_id=f"q:vocab:{domain_id}", question=f"what are the {label_en}",
            answer=answer, chunk_id=chunk_id, intent="vocabulary",
            module="vocabulary", tags=["vocabulary", domain_id],
            variants=[f"{label_en} words", list_en, f"{label_en} vocabulary",
                      *variants])

    for term, record in sorted(lexicon.items()):
        store.add_lexicon(term, gloss_fa=record["gloss"],
                          definition=record["definition"],
                          example=record["example"], level=record["level"],
                          chunk_id=record["chunk"], tags=record["domains"][:3])
        # The word card's other meanings travel with the entry. Nothing is
        # synthesised here: this is the same curated sense list the app's own
        # word card shows, kept so a lookup can answer an ambiguous word with
        # its senses instead of silently picking one.
        for position, sense in enumerate((senses.get(term) or {}).get("senses") or []):
            if not isinstance(sense, (list, tuple)):
                continue
            store.add_sense(
                term, position,
                pos=str(sense[0]) if len(sense) > 0 else "",
                definition=str(sense[1]) if len(sense) > 1 else "",
                fa=str(sense[2]) if len(sense) > 2 else "",
                example=str(sense[3]) if len(sense) > 3 else "")


def build_distinctions(store, encoder) -> None:
    # The source ships one pair twice (affect / effect); the two records carry
    # different halves of the explanation, so they are merged rather than one
    # silently replacing the other.
    merged: dict[str, dict] = {}
    for topic in _read("distinctions.json").get("topics") or []:
        topic_id = topic.get("id") or ""
        if not topic_id:
            continue
        if topic_id in merged:
            first = merged[topic_id]
            why = str(topic.get("why") or "")
            if why and why not in str(first.get("why") or ""):
                first["why"] = f"{first.get('why') or ''}\n{why}".strip()
            first["sides"] = (first.get("sides") or []) + (topic.get("sides") or [])
            keywords = topic.get("keywords") or {}
            for language in ("en", "fa"):
                bucket = first.setdefault("keywords", {}).setdefault(language, [])
                bucket.extend(keywords.get(language) or [])
            continue
        merged[topic_id] = dict(topic)
    for topic_id, topic in sorted(merged.items()):
        title = topic.get("title") or {}
        title_en = title.get("en") or topic_id
        title_fa = title.get("fa") or ""
        level = topic.get("level") or ""
        keywords = topic.get("keywords") or {}
        variants = [*(keywords.get("en") or []), *(keywords.get("fa") or [])]
        sides = [_pair(side) for side in (topic.get("sides") or [])[:4]]
        text = "\n".join(part for part in (
            f"Level {level}" if level else "",
            str(topic.get("why") or ""),
            "\n".join(f"- {row}" for row in sides if row),
        ) if part)
        heading = f"{title_en} · {title_fa}" if title_fa else title_en
        chunk_id = _chunk(store, encoder, chunk_id=f"diff:{topic_id}",
                          source="distinctions.json", section=topic_id,
                          title=heading, text=text, module="grammar",
                          tags=["difference", "grammar", level],
                          variants=variants, priority=1)
        answer = "\n".join(part for part in (
            heading, str(topic.get("why") or ""),
            "\n".join(f"- {row}" for row in sides[:2] if row),
        ) if part)
        _qa(store, faq_id=f"q:diff:{topic_id}", question=title_en, answer=answer,
            chunk_id=chunk_id, intent="grammar", module="grammar",
            tags=["difference", level],
            variants=[*variants, f"difference between {title_en}"])


def build_idioms(store, encoder) -> None:
    for group in _read("idioms.json").get("topics") or []:
        group_id = group.get("id") or ""
        if not group_id:
            continue
        title = group.get("title") or {}
        title_en = title.get("en") or group_id
        title_fa = title.get("fa") or ""
        level = group.get("level") or ""
        keywords = group.get("keywords") or {}
        variants = [*(keywords.get("en") or []), *(keywords.get("fa") or [])]
        idioms = group.get("idioms") or []
        rows = []
        for idiom in idioms[:10]:
            en = str(idiom.get("en") or "")
            fa = str(idiom.get("fa") or "")
            meaning = str(idiom.get("meaning") or "")
            example = str(idiom.get("example") or "")
            rows.append("\n".join(filter(None, [f"- {en} — {fa}" if fa else f"- {en}",
                                                meaning,
                                                f"  e.g. {example}" if example else ""])))
        text = "\n".join(part for part in (
            f"{len(idioms)} entries" + (f" · {level}" if level else ""),
            "\n".join(rows),
        ) if part)
        heading = f"{title_en} · {title_fa}" if title_fa else title_en
        chunk_id = _chunk(store, encoder, chunk_id=f"idioms:{group_id}",
                          source="idioms.json", section=group_id, title=heading,
                          text=text, module="idioms", tags=["idioms", level],
                          variants=variants)
        _qa(store, faq_id=f"q:idioms:{group_id}", question=title_en,
            answer="\n".join([heading, f"{len(idioms)} entries. First three:"] + rows[:3]),
            chunk_id=chunk_id, intent="idiom", module="idioms",
            tags=["idioms", level], variants=variants)


def build_slang(store, encoder) -> None:
    rows = _read("slang.json").get("slang") or []
    for index, row in enumerate(sorted(rows, key=lambda item: str(item.get("t") or ""))):
        term = str(row.get("t") or "").strip()
        if not term:
            continue
        reg = str(row.get("reg") or "informal")
        cat = str(row.get("cat") or "")
        en = str(row.get("en") or "")
        fa = str(row.get("fa") or "")
        aliases = [str(alias) for alias in (row.get("al") or []) if str(alias).strip()]
        text = "\n".join(part for part in (
            " · ".join(filter(None, [reg, cat])),
            en,
            fa,
        ) if part)
        _chunk(store, encoder,
               chunk_id=f"slang:{index:03d}:{_slug(term)}",
               source="slang.json", section=term, title=term, text=text,
               module="slang", tags=["slang", reg, cat],
               variants=[term, *aliases])


def build_phonetics(store, encoder) -> None:
    for section in _read("phonetics.json").get("sections") or []:
        section_id = section.get("id") or ""
        if not section_id:
            continue
        title = section.get("title") or {}
        title_en = title.get("en") or section_id
        title_fa = title.get("fa") or ""
        level = section.get("level") or ""
        blurb = _pair(section.get("blurb"))
        tip = _pair(section.get("tip"))
        rows: list[str] = []
        for group in section.get("groups") or []:
            name = _pair(group.get("name"))
            if name:
                rows.append(f"**{name}**")
            for row in group.get("rows") or []:
                rows.append(" · ".join(filter(None, [
                    str(row.get("ip") or ""), str(row.get("sub") or ""),
                    f"say: {row.get('say')}" if row.get("say") else "",
                    str(row.get("words") or "")])))
        text = "\n".join(part for part in (
            f"Level {level}" if level else "", blurb,
            "\n".join(rows[:12]), f"Tip: {tip}" if tip else "") if part)
        heading = f"{title_en} · {title_fa}" if title_fa else title_en
        chunk_id = _chunk(store, encoder, chunk_id=f"phonetics:{section_id}",
                          source="phonetics.json", section=section_id,
                          title=heading, text=text, module="phonetics",
                          tags=["phonetics", level],
                          variants=[title_en, title_fa, section_id,
                                    f"{title_en} sounds"])
        _qa(store, faq_id=f"q:phonetics:{section_id}",
            question=f"{title_en} pronunciation",
            answer="\n".join(part for part in (heading, blurb, f"Tip: {tip}" if tip else "") if part),
            chunk_id=chunk_id, intent="pronunciation", module="phonetics",
            tags=["phonetics", level],
            variants=[title_en, title_fa, section_id,
                      f"pronunciation {title_en}",
                      f"{section_id} pronunciation"])


def build_listening(store, encoder) -> None:
    for level in _read("listening.json").get("levels") or []:
        level_id = level.get("id") or ""
        if not level_id:
            continue
        title = level.get("title") or {}
        title_en = title.get("en") or level_id
        blurb = _pair(level.get("blurb"))
        sentences = level.get("sentences") or []
        shown = [_pair(sentence) for sentence in sentences[:8]]
        text = "\n".join(part for part in (
            f"{len(sentences)} sentences", blurb,
            "\n".join(f"- {row}" for row in shown if row)) if part)
        chunk_id = _chunk(store, encoder, chunk_id=f"listening:{level_id}",
                          source="listening.json", section=level_id,
                          title=title_en, text=text, module="listening",
                          tags=["listening", level_id],
                          variants=[f"listen {level_id}", f"listening {level_id}",
                                    _pair(title.get("fa"))])
        _qa(store, faq_id=f"q:listening:{level_id}",
            question=f"listening {level_id}",
            answer="\n".join(part for part in (
                title_en, blurb, f"{len(sentences)} sentences graded {level_id}. First three:",
                "\n".join(f"- {row}" for row in shown[:3] if row)) if part),
            chunk_id=chunk_id, intent="listening", module="listening",
            tags=["listening", level_id],
            variants=[f"listen {level_id}", f"{level_id} listening"])


def _register_term(value: str) -> str:
    """A guide entry as a searchable term: no trailing ellipsis, no punctuation."""
    term = re.sub(r"\s*(?:…|\.\.\.)\s*$", "", str(value or "").strip())
    return term.strip(" \"'`“”«»،,.:;!")


def build_register(store, encoder) -> None:
    data = _read("register.json")
    labels = {key: str((entry.get("label") or {}).get("en") or key).lower()
              for key, entry in (data.get("registers") or {}).items()}
    hints: dict[str, dict] = {}

    def hint(key: str) -> dict:
        # The normalised form is also the display form: it is what the learner
        # typed, and the guide's capitalisation ("Gonna…") belongs to a
        # sentence, not to a dictionary entry.
        return hints.setdefault(normalize(key), {"term": normalize(key),
                                                 "registers": [], "avoided": []})

    for register_id, entry in sorted((data.get("registers") or {}).items()):
        label = labels.get(register_id, register_id)
        markers = [_register_term(item) for item in entry.get("markers") or []]
        avoid = [_register_term(item) for item in entry.get("avoid") or []]
        for term in markers:
            if term and len(term) <= 40:
                hint(term)["registers"].append(register_id)
        for term in avoid:
            if term and len(term) <= 40:
                hint(term)["avoided"].append(register_id)
        text = "\n".join(part for part in (
            _pair(entry.get("use")),
            ", ".join(markers[:6]) and "Used in this register: " + ", ".join(markers[:6]),
            ", ".join(avoid[:6]) and "The guide avoids here: " + ", ".join(avoid[:6]),
        ) if part)
        heading = f"{label.title()} register"
        chunk_id = _chunk(store, encoder, chunk_id=f"register:{register_id}",
                          source="register.json", section=register_id,
                          title=heading, text=text, module="register",
                          tags=["register", "formality", register_id],
                          variants=[heading, label, f"{label} english",
                                    f"{label} register", register_id])
        _qa(store, faq_id=f"q:register:{register_id}", question=heading,
            answer="\n".join(part for part in (heading, text) if part),
            chunk_id=chunk_id, intent="register", module="register",
            tags=["register", register_id], variants=[label, register_id])

    for key, row in sorted(hints.items()):
        used = [labels.get(item, item) for item in row["registers"]]
        banned = [labels.get(item, item) for item in row["avoided"]]
        note = "The register guide"
        if used:
            note += f" uses it in {' and '.join(used)} English"
        if banned:
            note += (" and" if used else "") + \
                    f" lists it among the words {' and '.join(banned)} English avoids"
        store.add_register_hint(row["term"], registers=row["registers"],
                                avoided=row["avoided"], note=note + ".")

    for channel in data.get("channels") or []:
        channel_id = channel.get("id") or ""
        if not channel_id:
            continue
        title = channel.get("title") or {}
        title_en = title.get("en") or channel_id
        title_fa = title.get("fa") or ""
        blurb = _pair(channel.get("blurb"))
        pairs = channel.get("pairs") or []
        rows = [_flatten(pair) for pair in pairs[:6]]
        text = "\n".join(part for part in (
            blurb, "\n".join(f"- {row}" for row in rows if row)) if part)
        heading = f"{title_en} · {title_fa}" if title_fa else title_en
        chunk_id = _chunk(store, encoder, chunk_id=f"register:{channel_id}",
                          source="register.json", section=channel_id,
                          title=heading, text=text, module="register",
                          tags=["register", "formality"],
                          variants=[title_en, title_fa, f"{title_en} formality"])
        _qa(store, faq_id=f"q:register:{channel_id}",
            question=f"register {title_en}",
            answer="\n".join(part for part in (
                heading, blurb,
                "\n".join(f"- {row}" for row in rows[:2] if row)) if part),
            chunk_id=chunk_id, intent="register", module="register",
            tags=["register"], variants=[title_en, f"{title_en} register"])


def build_jokes(store, encoder) -> None:
    for joke in _read("jokes.json") or []:
        joke_id = joke.get("id") or ""
        if not joke_id:
            continue
        setup = str(joke.get("setup") or "")
        punchline = str(joke.get("punchline") or "")
        translation = joke.get("translation") or {}
        text = "\n".join(part for part in (
            punchline,
            "\n".join(filter(None, [str(translation.get("setup") or ""),
                                    str(translation.get("punchline") or "")])),
        ) if part)
        _chunk(store, encoder, chunk_id=f"jokes:{joke_id}",
               source="jokes.json", section=joke_id,
               title=setup or joke_id, text=text, module="jokes",
               tags=["joke", str(joke.get("category") or "")],
               variants=[str(joke.get("category") or ""), "joke", "funny",
                         *(str(word) for word in (joke.get("keywords") or []))])


def build_daily(store, encoder) -> None:
    data = _read("daily.json")
    readme = data.get("_readme") or []
    counts = [f"{len(data.get(key) or [])} {label}" for key, label in (
        ("words", "words"), ("expressions", "expressions"),
        ("conversations", "conversations"))]
    text = "\n".join(part for part in (
        "A catalog of " + ", ".join(counts) + ".",
        "\n".join(f"- {line}" for line in readme[:8])) if part)
    _chunk(store, encoder, chunk_id="daily:rotation", source="daily.json",
           section="rotation", title="Daily English rotation", text=text,
           module="daily", tags=["daily", "rotation"],
           variants=["daily english", "word of the day", "how does the daily word work"])
    # The daily catalog is also a set of real taught words - "busy" is the first
    # one - so a lookup for them works before they ever come round in the rotation.
    for word in data.get("words") or []:
        term = str(word.get("en") or "").strip()
        if not term or _has_lexicon(store, term):
            continue
        definition = _pair(word.get("def"))
        example = (word.get("examples") or [{}])[0]
        store.add_lexicon(
            term, gloss_fa=str(word.get("fa") or ""),
            definition=definition.split("\n")[0],
            example=str(example.get("en") or ""),
            level=str(word.get("level") or ""), chunk_id="daily:rotation",
            tags=["daily"])
        related = [str(item) for item in
                   (word.get("syn") or []) + (word.get("ant") or [])
                   if str(item).strip()]
        if related:
            store.add_synonym(term.lower(), related)


def _has_lexicon(store, term: str) -> bool:
    row = store.conn.execute("SELECT 1 FROM lexicon WHERE term = ?",
                             (term.lower(),)).fetchone()
    return row is not None


def build_corrections(store, encoder) -> None:
    rules = _read("corrections.json").get("rules") or []
    rows = []
    for rule in rules[:16]:
        label = str(rule.get("label") or "")
        fix = str(rule.get("fix") or "")
        why = str(rule.get("why") or "")
        rows.append("\n".join(filter(None, [f"- {label}: {fix}" if fix else f"- {label}", why])))
    text = "\n".join(part for part in (
        f"{len(rules)} checked mistakes a learner actually makes.",
        "\n".join(rows)) if part)
    _chunk(store, encoder, chunk_id="corrections:rules",
           source="corrections.json", section="rules",
           title="Learner mistakes the app corrects", text=text,
           module="grammar", tags=["mistakes", "grammar"],
           variants=["common mistakes", "my mistakes", "اشتباه‌های رایج"])


def build_books(store, encoder) -> None:
    for book in _read("books.json").get("books") or []:
        book_id = book.get("id") or ""
        if not book_id:
            continue
        lessons = book.get("lessons") or []
        words: list[str] = []
        for lesson in lessons[:2]:
            for entry in (lesson.get("words") or [])[:8]:
                gloss = entry.get("fa") or ""
                definition = entry.get("def_en") or ""
                words.append("\n".join(filter(None, [
                    f"- {entry.get('word')} — {gloss}" if gloss else f"- {entry.get('word')}",
                    definition])))
        text = "\n".join(part for part in (
            f"{book.get('title')} · {book.get('title_fa')}",
            str(book.get("author") or ""),
            f"{len(lessons)} lessons",
            "\n".join(words)) if part)
        _chunk(store, encoder, chunk_id=f"books:{book_id}",
               source="books.json", section=book_id,
               title=f"{book.get('title')} · book", text=text, module="books",
               tags=["books", "reading"],
               variants=[str(book.get("title") or ""), str(book.get("title_fa") or ""),
                         "books", "library"])


def build_faq(store, encoder) -> None:
    with open(DATA / "app_faq.json", encoding="utf-8") as handle:
        entries = json.load(handle)["faq"]
    for entry in entries:
        faq_id = f"faq:{entry['id']}"
        questions = entry.get("questions") or []
        if not questions:
            continue
        text = entry["answer"]
        _chunk(store, encoder, chunk_id=faq_id, source="app_faq.json",
               section=entry["id"], title=questions[0], text=text,
               module=entry.get("module") or "app",
               tags=entry.get("tags") or [], variants=questions[1:],
               priority=3, template="answer.canonical")
        _qa(store, faq_id=faq_id, question=questions[0], answer=text,
            chunk_id=faq_id, intent=entry.get("intent") or "app",
            module=entry.get("module") or "app",
            tags=entry.get("tags") or [], variants=questions[1:])


INDEXES = [
    ("grammar", "Grammar lessons"),
    ("phrases", "Phrase sets"),
    ("vocabulary", "Vocabulary domains"),
    ("slang", "Slang bank"),
    ("idioms", "Idioms"),
    ("phonetics", "Pronunciation sections"),
    ("listening", "Listening practice"),
    ("register", "Register and formality"),
    ("books", "Books and library"),
    ("daily", "Daily English"),
    ("jokes", "Jokes"),
]


def build_indexes(store, encoder) -> None:
    """One browsable entry per module, so a bare category word answers.

    "slang" and "grammar" are requests for a shelf, not for a lesson. Each
    index lists what is actually in its module, read back from the chunks that
    were just built - so the list can never claim content the build did not add.
    """
    for module, label in INDEXES:
        rows = store.conn.execute(
            "SELECT chunk_id, title FROM chunk WHERE app_module = ?"
            " AND chunk_id NOT LIKE 'index:%' ORDER BY title", (module,)).fetchall()
        if not rows:
            continue
        titles = [row["title"] for row in rows]
        shown = titles[:MAX_LISTING]
        more = len(titles) - len(shown)
        text = "\n".join(part for part in (
            f"{len(titles)} entries in {label.lower()}.",
            "\n".join(f"- {title}" for title in shown),
            f"… and {more} more." if more > 0 else "") if part)
        chunk_id = _chunk(store, encoder, chunk_id=f"index:{module}",
                          source="index", section=module, title=label, text=text,
                          module=module, tags=["index", module],
                          variants=[module, label, f"{module} list",
                                    f"show me {module}", f"all {module}",
                                    f"{label.lower()} list"])
        _qa(store, faq_id=f"q:index:{module}", question=module,
            answer=f"**{label}**\n\n{text}", chunk_id=chunk_id,
            intent=module, module=module, tags=["index"],
            variants=[label, f"{module} list", f"show me {module}",
                      f"all {module}", f"what {module} is there"])


def build_synonyms(store, encoder) -> None:
    with open(DATA / "synonyms.json", encoding="utf-8") as handle:
        data = json.load(handle)["synonyms"]
    existing = store.synonyms()
    for term, expansions in data.items():
        merged = list(existing.get(term) or [])
        for item in expansions:
            if item not in merged:
                merged.append(item)
        store.add_synonym(term, merged)


BUILDERS = [
    ("vocabulary", build_vocabulary),
    ("grammar", build_grammar),
    ("phrases", build_phrases),
    ("distinctions", build_distinctions),
    ("idioms", build_idioms),
    ("slang", build_slang),
    ("phonetics", build_phonetics),
    ("listening", build_listening),
    ("register", build_register),
    ("daily", build_daily),
    ("corrections", build_corrections),
    ("books", build_books),
    ("jokes", build_jokes),
    ("faq", build_faq),
    ("indexes", build_indexes),
    ("synonyms", build_synonyms),
]


def build(path: str | Path = DEFAULT_OUT, *, encoder_name: str = "hashing",
          verbose: bool = False) -> dict:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    store = open_store(path)
    encoder = load_encoder(encoder_name)
    for label, builder in BUILDERS:
        builder(store, encoder)
        if verbose:
            print(f"  {label:12s} {store.counts()['chunk']:5d} chunks")
    store.commit()
    counts = store.counts()
    store.set_meta("built", BUILT)
    store.set_meta("version", VERSION)
    store.set_meta("encoder", encoder.name)
    store.set_meta("dim", getattr(encoder, "dim", 0))
    store.set_meta("counts", counts)
    store.set_meta("sources", sorted({
        row[0] for row in store.conn.execute("SELECT DISTINCT source FROM chunk")}))
    store.commit()
    report = {"path": str(path), "encoder": encoder.name, **counts}
    if verbose:
        print(f"built {report}")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--encoder", default="hashing", choices=["hashing", "minilm"])
    args = parser.parse_args()
    report = build(args.out, encoder_name=args.encoder, verbose=True)
    print(f"knowledge base: {report['path']}")
    print(f"chunks {report['chunk']} · canonical {report['qa']} · "
          f"taught words {report['lexicon']} · synonyms {report['synonym']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
