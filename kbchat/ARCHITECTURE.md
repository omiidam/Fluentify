# kbchat — a local, knowledge-base-only chatbot (no LLM)

Fluentify's assistant answers from the app's own content. There is no language
model, no sampling, no API key and no network call anywhere in the answer path:
every reply is either a **written canonical answer**, a **structured lexicon
record**, or a **chunk of the shipped content** rendered through a **template**.
When the knowledge base cannot support an answer, the system says so and offers
the nearest written questions.

This document is the deliverable set the brief asks for: the architecture, the
code map, the knowledge-base schema, the retrieval design and its constants,
the template library, the synonym/glossary structure, the evaluation report and
the deployment checklist — each one tied to the file that implements it.

```
python3 -m kbchat.ingest          # build the knowledge base from the app's data
python3 -m kbchat                 # terminal channel (REPL, or one question)
python3 -m kbchat.eval.run_eval   # golden-set metrics + report
python3 tools/check_kbchat.py     # this subsystem's own test suite (97 checks)
```

---

## 1. Architecture

```
                          user message
                                │
┌───────────────────────────────▼─────────────────────────────────────────┐
│ CONTROLLER  kbchat/controller/                                          │
│                                                                         │
│  safety.check ──► refusal (PII / injection) ───────────────► Reply      │
│  memory.rewrite      follow-up ("its opposite") → full question         │
│  normalize.run       fold · tokenize · repair spelling · expand synonyms│
│  entities.extract    word · level · module · code · phrase              │
│  intent.classify     rules first, nearest-centroid second               │
│  router._route ──► Model calls, one decision per step                   │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │  (asks only; never answers by itself)
┌───────────────────────────────▼─────────────────────────────────────────┐
│ MODEL  kbchat/model/                                                    │
│                                                                         │
│  Tier 1  qa table ── exact / inverted-index fuzzy (gate 85)             │
│  Structured  lexicon ── term, Persian gloss, definition, example        │
│  Tier 2  chunk table ── dense (signed-hash encoder) + BM25 → fusion     │
│          boosters: priority · title · tags · module · verbatim phrase   │
│          confidence gate 0.55 → nothing passes, nothing is returned     │
│  templates.render ── slot filling, no generation                        │
│  memory ── session slots in SQLite                                      │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │  Reply (six-field contract)
┌───────────────────────────────▼─────────────────────────────────────────┐
│ VIEW  kbchat/view/render.py · __main__.py · api.py                      │
│  markdown (web) · text (terminal) · JSON (API)                          │
│  citations + confidence, always; no retrieval, no logic                 │
└─────────────────────────────────────────────────────────────────────────┘
```

### Layer map

| Layer | File | Responsibility |
|---|---|---|
| Model | `model/store.py` | SQLite schema, two tiers, lexicon, synonyms, session, turn log |
| Model | `model/embed.py` | encoder protocol + `HashingEncoder` (default) + `SentenceTransformerEncoder` (optional) |
| Model | `model/bm25.py` | BM25Okapi over chunk terms |
| Model | `model/retriever.py` | canonical lookup, hybrid retrieval, fusion, boosters, gate, lexicon lookup |
| Model | `model/templates.py` | template engine (`{{slot}}`, filters, optional blocks) |
| Model | `model/memory.py` | session slots, follow-up detection and rewriting |
| Controller | `controller/normalize.py` | folding, tokenizing, spelling repair, synonym expansion |
| Controller | `controller/intent.py` | rule rules first, idf-weighted centroid second |
| Controller | `controller/entities.py` | word, CEFR level, module, code, phrase |
| Controller | `controller/safety.py` | PII redaction for logs, refusal checks |
| Controller | `controller/router.py` | the pipeline, the gate, the fallback ladder, logging |
| Controller | `contract.py` | the six-field reply and its validation |
| View | `view/render.py` | markdown / text / JSON channel adapters |
| View | `__main__.py`, `api.py` | terminal and HTTP channels |
| Build | `ingest.py` | corpus → chunks → canonical questions → lexicon → synonyms |
| Build | `data/*.json` | written app FAQ, templates, synonym dictionary |
| Eval | `eval/golden.json`, `eval/run_eval.py` | 64 golden questions, metrics, floors |

---

## 2. One request, step by step

The brief's Part 9 loop, as implemented in `Router.answer`:

1. **Safety** — `safety.check(message)`: an email, phone or account number, or
   an attempt to rewrite the instructions, is refused with a written template.
   The logged copy is scrubbed (`safety.scrub`).
2. **Memory** — a short message with no content of its own ("its opposite?",
   "more") is rewritten into a complete question using the session's `word` or
   `topic` slot. A message with content of its own is never rewritten.
3. **Normalize** — fold Persian variants, apostrophes, NFKC, case; tokenize;
   repair a token one edit from a KB word; expand curated synonyms. The
   expansion can only add terms, so it cannot break a match that already worked.
4. **Classify** — rules claim greeting / thanks / goodbye / help / joke / app /
   pronunciation / lookup / slang / idiom / grammar / phrases; everything else
   is scored against one idf-weighted centroid per intent. The result is a
   routing hint (module filter, template family, fallback branch) — never the
   answer.
5. **Extract** — word (from `define X`, `معنی X`, a quoted term, or a bare known
   word), CEFR level, module, error/app code, and the *phrase* a lookup-shaped
   question is about.
6. **Tier 1, exact only** — `Retriever.canonical_exact`: a written question the
   message *is* is served verbatim. A merely similar row (the fuzzy score at
   ≥ 85) is held back until the more specific routes below have had their look.
7. **Register** — a formality question ("is gonna formal") about an expression
   the register guide lists is answered from that guide's markers and avoid
   lists, citing the guide's section. An unlisted word is not invented into a
   register.
8. **Contrast** — "difference between X and Y" where both are known words but
   no written contrast exists: both entries are shown side by side, with an
   explicit note that the base records the two words and does not claim a
   comparison. A written distinction (affect/effect, borrow/lend) wins earlier
   as canonical.
9. **Structured** — a definition-shaped question about a known word
   (`define X`, `definition of X`, `what does X mean`, `معنی X`) is answered
   from the word entry before any fuzzy question match. The entry shows every
   sense on the word card when there is more than one; when the dictionary
   sense on file is a different meaning from the taught gloss ("right" as a
   legal entitlement), it says so instead of asserting it. A synonym/antonym
   question is answered from the synonym table, or explicitly refused as a
   gap.
10. **Tier 1, fuzzy** — a rephrasing sharing a content term and scoring ≥ 85
    now serves the written answer.
11. **Tier 2** — hybrid retrieval over chunks: metadata filter first, then
    dense + BM25, fusion, boosters, gate. A hit between 0.55 and 0.62 is
    offered as "the closest match", not asserted as the answer.
12. **Gate** — below 0.55 nothing is returned. The Controller reports the best
    score honestly and offers the three nearest written questions.
13. **Assemble** — a template fills with the chunk or record.
14. **Reply** — the six contract fields; the View renders it.
15. **Log** — the turn table keeps the scrubbed query, intent, route, ids,
    scores, latency and the fallback flag.

---

## 3. Knowledge base

### Two tiers + structured records

| Tier | Table | Answers | Determinism |
|---|---|---|---|
| 1 | `qa` | a question that is written down, served **verbatim** | total |
| structured | `lexicon` | a taught word: gloss, definition, example, level | total |
| 2 | `chunk` | open questions, composed from the retrieved section | deterministic given the same ranking |

The taught layer wins over the dictionary: a word's meaning in the chat is the
one the Vocabulary card prints. `lexicon` is built from `vocab_use.json`
(level, domains), `senses.json` (primary definition) and `vocab_examples.json`
(first example), with the daily catalog added for words that only appear there.

### What is ingested, and how it is chunked

Structure-aware: **one section, one chunk**; headings, Q/A pairs and tables are
kept intact; no chunk is a sliding window across two lessons. 664 chunks, by
source (`SELECT source, COUNT(*) … GROUP BY source`):

| Source | Chunks | Module |
|---|---|---|
| `slang.json` | 337 entries | `slang` |
| `glossary.json` (+ `vocab_use.json`) | 70 domains — 2,278 lexicon rows | `vocabulary` |
| `phrases.json` | 69 phrase sets | `phrases` |
| `distinctions.json` | 56 pairs (57 records; one duplicated pair merged) | `grammar` |
| `grammar.json` | 48 lessons | `grammar` |
| `kbchat/data/app_faq.json` | 25 written app questions → Tier 1 | `app`, `account`, … |
| `phonetics.json` | 18 sections | `phonetics` |
| built last | 11 module indexes ("what is in the slang bank") | each module |
| `jokes.json` | 10 jokes | `jokes` |
| `idioms.json` | 6 groups | `idioms` |
| `listening.json` | 6 CEFR levels | `listening` |
| `books.json` | 3 books | `books` |
| `register.json` | 3 channels | `register` |
| `corrections.json` | 1 rule book (72 learner mistakes) | `grammar` |
| `daily.json` | 1 rotation entry (+ 60 lexicon words) | `daily` |

Canonical questions total **312**: one per lesson, phrase set, domain, pair,
idiom group, phonetic section, listening level, register channel, module index
and app FAQ entry. Duplicate ids are **merged or skipped, never overwritten** —
the source ships `affect_vs_effect` twice, and "last one wins" had silently
replaced half of the explanation.

Metadata per chunk: `chunk_id · source · section · app_module · access_level ·
tags · version · date · lang · priority · title · question_variants ·
answer_template_id · tokens · vector`.

### Schema (SQLite DDL)

The full DDL is `SCHEMA` in `kbchat/model/store.py`; it is applied on open, so a
new KB needs no migration step. The two retrieval tables:

```sql
CREATE TABLE qa (
    faq_id        TEXT PRIMARY KEY,
    question      TEXT NOT NULL,
    variants      TEXT NOT NULL DEFAULT '[]',   -- JSON list
    answer        TEXT NOT NULL,
    chunk_id      TEXT NOT NULL DEFAULT '',
    intent        TEXT NOT NULL DEFAULT 'lookup',
    app_module    TEXT NOT NULL DEFAULT 'general',
    access_level  TEXT NOT NULL DEFAULT 'public',
    tags          TEXT NOT NULL DEFAULT '[]',
    version       TEXT NOT NULL DEFAULT '1',
    date          TEXT NOT NULL
);

CREATE TABLE chunk (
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
    tokens             TEXT NOT NULL,             -- BM25 terms, space-joined
    vector             TEXT NOT NULL              -- JSON {dimension: weight}
);
```

`lexicon`, `synonym`, `session`, `turn` and `meta` follow the same pattern
(structured rows + JSON for the small nested bits). `turn` is the observability
table; `meta` carries the build's version, encoder, dimension and counts.

Two smaller tables carry judgement, not extra prose:

- `sense(term, position, pos, definition, fa, example)` — the curated sense
  list the app's own word card shows, primary sense first. 2,501 rows over 2,278
  taught words. It is what lets an ambiguous word answer with its meanings
  instead of whichever one the row happened to be filed under.
- `register_hint(term, registers, avoided, note)` — the expressions the
  register guide's markers and avoid lists name, with the guide's own evidence
  line. 28 rows, read from `register.json`; no inferred formality labels.

One connection **per thread** (`threading.local`): a shared connection failed
under the threaded HTTP channel ("SQLite objects created in a thread can only be
used in that same thread"), and `check_same_thread=False` alone then failed with
"bad parameter or other API misuse" under two concurrent requests. SQLite
serialises writers across connections by itself; the module does not try to.

**The vector store is the `vector` column.** That is a deliberate stand-in for
ChromaDB/FAISS: at 664 chunks a JSON column read once at load is faster than a
service, has no dependency, and survives the APK. The encoder interface is the
swap point — see §8.

---

## 4. Retrieval

### Canonical (Tier 1)

```
key = normalize(message)
key in qa_exact                      → 100.0
else score only rows sharing a term  → max(jaccard(terms), 0.9·ratio)
     guard: a 1–2 word query cannot score 100 against a much longer question
     gate: 85
```

The two gates exist for different reasons. The canonical gate catches
rephrasings; the length guard catches *containment* — "grammar" is contained in
"There is / There are grammar" once stopwords are gone, and without the guard a
bare word was answered by whichever lesson happened to be listed first.

The index exists for latency: scoring every written variant per message cost
~300 ms; an exact dict plus a term postings list costs ~0.3 ms on the same
machine.

### Hybrid (Tier 2)

```
filter   chunk.access_level == requested AND (hint is None or module matches)
dense    cosine(encoder.embed(content terms), chunk.vector)        weight 0.62
sparse   BM25(query terms) / max BM25 over the filtered candidates  weight 0.38
boost    +0.04 × priority (cap)      +0.10 × title-term overlap
         +0.12 if the query's terms are all in the title
         +0.06 if a question variant contains every query term
         +0.12 if the whole phrase appears verbatim in title or text
         +0.03 per shared tag (cap 0.06)   +0.04 if the module matches the hint
score    min(1, 0.62·dense + 0.38·sparse + boost)
union    the dense top-15 ∪ the lexical top-15, then rank the union
gate     0.55 — below it, nothing is returned
```

Fusion is a weighted sum rather than RRF because the score is reused as
*confidence*: RRF produces rank points that mean nothing to a user, while a
weighted sum stays in 0..1 and moves monotonically with evidence. The weights
are constants in `model/retriever.py`, and the eval harness (§6) is how they
are tuned — change one, rerun, compare recall@5 and p95.

The module hint is a **hint**: if nothing in that module clears the gate, the
whole base is searched before the fallback runs. This is what lets
"spill the beans" (classified as a phrase question) reach the idiom bank.

### Structured lookup

`lexicon` is keyed by the English term *and* by each comma-separated Persian
gloss, so «سیب» reaches `apple`. Fuzzy matching is bucketed by first letter and
memoised, and skipped for anything longer than two words — a sentence is never
a misspelling of a headword. A correction must also beat the next candidate by
four points: "right" and "write" are both one typo from the same input, and
guessing between them would turn a typo into a confident wrong answer.

A structured answer is allowed to know that it knows only one thing:

- **several senses** → all of them, numbered, each with its part of speech,
  definition and Persian, when the first sense's Persian matches the taught
  gloss;
- **a withdrawn sense** → if the dictionary sense on file is a different
  meaning from the taught gloss, the answer says that and does not print the
  dictionary definition as if it were the lesson's meaning;
- **no written contrast** → the two entries are shown with an explicit note
  that the base holds no comparison for the pair;
- **a weak retrieval hit** → introduced as the closest match with its score,
  never as an assertion.

---

## 5. Templates

`kbchat/data/templates.json`. Three constructs, no logic:

```
{{slot}}                the value
{{items|bullets}}       a list through one of: bullets · join · lines · plain
{{#slot}}…{{/slot}}     a block that disappears when the slot is empty
```

| Template | Kind | Slots | Used by |
|---|---|---|---|
| `answer.canonical` | retrieval | answer | Tier 1 |
| `answer.chunk` | retrieval | title, text | Tier 2 |
| `answer.chunk.related` | retrieval | title, text, also_title, also_text | two near-equal hits |
| `answer.chunk.weak` | retrieval | title, text, confidence | a hit just above the gate |
| `answer.lexicon` | lookup | word, gloss, definition, example, level, note | structured tier |
| `answer.senses` | lookup | word, gloss, senses, level, count | a word with several meanings |
| `answer.difference` | lookup | word_a, gloss_a, definition_a, example_a, word_b, gloss_b, definition_b, example_b, note | a pair with no written contrast |
| `answer.register` | lookup | word, verdict, note | a formality question |
| `answer.synonyms` | lookup | word, items | synonym question |
| `answer.synonyms.none` | fallback | word | documented gap |
| `smalltalk.greeting` / `.thanks` / `.goodbye` / `.help` | voice | (help: chunks, words, questions) | small talk |
| `fallback.clarify` | fallback | options, hint | below the gate |
| `fallback.hint` | fallback | word | the word is known, the question is not |
| `fallback.empty` | fallback | — | empty input |
| `safety.pii` / `safety.injection` | refusal | — | guardrails |

`Templates.slots()` reads the declarations out of the body, so the check suite
can prove that **no template leaves a literal `{{slot}}`** in an answer and that
every template the router names exists. That is the failure this design is most
exposed to: a missing slot is invisible in review and very visible to a learner.

---

## 6. Evaluation

`python3 -m kbchat.eval.run_eval` runs 70 golden questions (`eval/golden.json`,
English and Persian, tier 1 + retrieval + small talk + required refusals) twice
each, and writes `kbchat/out/eval_report.md`.

Measured on this machine (664 chunks · 312 canonical · 2,278 words · 105
synonym rows), `hashing` encoder, gate 0.55:

| metric | value | floor |
|---|---|---|
| top-1 accuracy (expected answer cited first) | **1.000** | 0.85 |
| recall@5 (expected answer in the five candidates) | **1.000** | 0.92 |
| route accuracy (the path the knowledge calls for) | **1.000** | 0.85 |
| intent accuracy | **1.000** | — |
| refusal accuracy (fallback exactly where required) | **1.000** | 1.00 |
| fallback rate | 0.031 | — |
| determinism (same message, same answer) | **1.000** | 1.00 |
| latency p50 / p95 | 6 / 131 ms | p95 ≤ 300 ms |
| Tier-1 (canonical + lexicon) p95 | **14 ms** | ≤ 300 ms |

The p95 is dominated by the two gibberish questions, which run the spelling
repair; a supported question is under a millisecond. Single-machine, single-run
numbers: treat them as a regression baseline, not a benchmark.

### Report template

```markdown
# Evaluation report — kbchat
- questions: N · golden set kbchat/eval/golden.json
- knowledge base: C chunks · Q canonical questions · W taught words · encoder
- confidence gate: 0.55
| metric | value | floor |
| top-1 | | 0.85 |
| recall@5 | | 0.92 |
| route | | 0.85 |
| refusal | | 1.00 |
| fallback rate | | — |
| determinism | | 1.00 |
| p50 / p95 latency | | p95 ≤ 300 ms |
| Tier-1 p95 | | ≤ 300 ms |
## Failures
- `question` → route, cited ids, expected id
```

`below_floors()` returns the missed floors and `run_eval` exits 1 on them, so
this is a gate rather than a dashboard.

---

## 7. Guardrails

| Rule | Where |
|---|---|
| No fabrication | every non-fallback reply carries a citation or comes from a template; `contract.validate` refuses the alternative |
| Citations | `source_chunk_ids` always; `faq_id` on the Tier-1 path |
| Confidence gate | 0.55, `retriever.search` + `router._retrieve` |
| Scope control | no match → refusal with the three nearest written questions |
| Access control | `access_level` filter applied to the candidate set *before* ranking |
| PII | `safety.check` refuses; `safety.scrub` redacts the logged copy |
| Injection | pattern refusal (`safety.injection`) — there is no prompt to hijack, and the refusal says so |
| Rate limit | 60 requests / minute per client in `api.py` |
| Logging | `turn` table: scrubbed query, normalized text, intent, route, ids, confidence, latency, fallback flag |
| Determinism | blake2b feature hashing, stable sort with `chunk_id` tie-break, no timestamps in scoring |

---

## 8. Stack: what the brief names, and what runs here

The brief specifies ChromaDB/FAISS, `rank_bm25`, `sentence-transformers`,
RapidFuzz, spaCy, scikit-learn, Jinja2, FastAPI and React. This project ships
**stdlib only** and offline into an APK, so each of those is either replaced by
an equivalent in the standard library or kept as a one-argument adapter.

| Brief | Here | Why, and how to switch |
|---|---|---|
| ChromaDB / FAISS | `chunk.vector` JSON column | 664 vectors, read once; no service, no dependency. `Retriever` reads `chunk["vector"]`, so a Chroma adapter is a loader swap |
| sentence-transformers | `HashingEncoder` (signed feature hashing, dim 512, L2) | a 90 MB model cannot be required to boot an offline app. `load_encoder("minilm")` returns `SentenceTransformerEncoder`, which implements the same `.embed()`/`.cosine()`; vectors are stored with their dimension in `meta` |
| `rank_bm25` | `model/bm25.py` (BM25Okapi, k1 1.5, b 0.75) | 40 lines, same formula |
| RapidFuzz | `text.similarity` (difflib) + `token_set_similarity` (Jaccard over terms) + `edit_distance` | same 0–100 scale, same 85 gate |
| SymSpell / Hunspell | `Normalizer.repair` (bucketed edit distance 1–2) | 8,900-word vocabulary; a dictionary-sized spell checker would need a real wordlist |
| spaCy / NLTK | `text.stem` (four suffixes) + regex/gazetteer entities | the corpus is titles and labels; a full stemmer over-merges here |
| scikit-learn classifier | `IntentClassifier`: rules + idf-weighted nearest centroid | same idea, no training run, no drift between processes |
| Jinja2 | `model/templates.py` | two constructs are all the templates use |
| FastAPI | `api.py` (`http.server`), plus a documented `respond()` for a FastAPI mount | no dependencies in the app |
| React / Streamlit | `view/render.py` + `__main__.py` | three channels: markdown, text, JSON |

---

## 9. Adding knowledge

Three ways, in order of preference:

1. **A written question** — add to `kbchat/data/app_faq.json` (`id`, `module`,
   `tags`, `questions`, `answer`) and rebuild. Use this when the answer is a
   statement of fact about the app: it is served verbatim and cannot drift.
2. **A chunk of shipped content** — a new builder in `ingest.py`, or extend the
   variants of an existing one. Use this for material that reads like a lesson.
3. **A word or a synonym** — nothing to write: `lexicon` follows
   `vocab_use.json`/`senses.json`/`vocab_examples.json`, and `synonym` follows
   `data/synonyms.json` and the daily catalog's `syn`/`ant`.

Then:

```
python3 -m kbchat.ingest --out kbchat/out/fluentify_kb.sqlite3
python3 -m kbchat.eval.run_eval        # floors first
python3 tools/check_kbchat.py          # then the subsystem's promises
```

A new app feature with no entry is a *content* gap, not a bug: the assistant
will refuse it honestly, and the fallback list shows what it does know. The
fix is a FAQ entry, not a threshold.

---

## 10. Deployment checklist

- [ ] **Build the base at release**: `python3 -m kbchat.ingest`. `kbchat/out/`
      is gitignored; the KB is generated, versioned by `meta.version` and
      rebuilt whenever an ingested JSON changes.
- [ ] **Persist the store**: one SQLite file in WAL mode. Copy it with the app;
      do not open it read-write from two processes (the HTTP server is the one
      writer).
- [ ] **Encoder**: keep `hashing` for the APK. Switching to `minilm` means
      rebuilding the base (vectors are dimension-specific) and bundling the
      model; `meta.dim` records which one built it.
- [ ] **Vector store**: if the corpus outgrows a few thousand chunks, move
      `chunk.vector` to FAISS/Chroma behind the same `Retriever` loader and
      keep SQLite as the metadata store.
- [ ] **Run the gates**: `python3 tools/check_kbchat.py` (97 checks) and
      `python3 -m kbchat.eval.run_eval` (exit 0). Both are in the repo's
      `tools/check_all.py`.
- [ ] **Logging**: the `turn` table is the trace. Rotate it (`DELETE FROM turn
      WHERE ts < …`); it carries no personal details by construction.
- [ ] **Monitoring**: watch fallback rate (a rising rate means content, not
      tuning), top-1 on the golden set, and p95 latency. Any encoder, weight or
      gate change must move those numbers, not just the answers you happened to
      try.
- [ ] **Access control**: chunks default to `public`; anything private gets
      `access_level='internal'` at ingest and is filtered before ranking.
- [ ] **Re-index on app change**: ingest is deterministic, so a rebuild is a
      diff of `chunk_id`s — a removed id is a removed capability.
