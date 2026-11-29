"""Hybrid retrieval: canonical lookup, then dense + lexical fusion, gated.

The order is the brief's, and it matters:

  1. canonical - an exact or near-exact question is answered from the written
     Q/A row, verbatim, at high confidence. This is the deterministic path.
  2. metadata filter - module, access level and tags narrow the candidate set
     *before* ranking, so a private or out-of-module chunk can never win.
  3. hybrid - cosine over the encoder's sparse vectors and BM25 over the same
     chunk's terms, fused by a weighted sum (RRF is worse here: with ~600
     chunks the two rankers agree too often for rank-only fusion to add
     anything, and a weighted sum keeps the score meaningful as a confidence).
  4. boosters - section priority, title overlap, tag match, module match.
  5. gate - a score below the threshold returns nothing, and the Controller
     runs the fallback ladder instead of guessing.
"""

import re
from dataclasses import dataclass

from ..contract import MIN_CONFIDENCE
from ..text import normalize, raw_tokens, similarity, terms
from .bm25 import BM25

DENSE_WEIGHT = 0.62
SPARSE_WEIGHT = 0.38
K_DENSE = 15
K_SPARSE = 15
CANONICAL_GATE = 85.0


@dataclass
class Hit:
    chunk: dict
    dense: float
    sparse: float
    boost: float
    score: float

    @property
    def chunk_id(self) -> str:
        return self.chunk["chunk_id"]

    @property
    def title(self) -> str:
        return self.chunk["title"]

    @property
    def text(self) -> str:
        return self.chunk["text"]

    @property
    def template(self) -> str:
        return self.chunk.get("answer_template_id") or "answer.chunk"

    def as_dict(self) -> dict:
        return {"chunk_id": self.chunk_id, "title": self.title,
                "score": round(self.score, 4)}


class Retriever:
    def __init__(self, store, encoder, *, k_dense: int = K_DENSE,
                 k_sparse: int = K_SPARSE):
        self.store = store
        self.encoder = encoder
        self.k_dense = k_dense
        self.k_sparse = k_sparse
        self.chunks: list[dict] = store.chunks()
        self.index = {chunk["chunk_id"]: position
                      for position, chunk in enumerate(self.chunks)}
        self.bm25 = BM25([chunk["tokens"] for chunk in self.chunks])
        self.qas: list[dict] = store.qas()
        # Canonical lookup is an index, not a scan: one dict for an exact
        # question and a term postings list for a rephrasing. Scanning 300 rows
        # with a fuzzy ratio per variant cost ~300ms a message, which is the
        # whole latency budget for the exact-match path.
        self.qa_exact: dict[str, dict] = {}
        self.qa_entries: list[tuple[dict, str]] = []
        self.qa_postings: dict[str, list[int]] = {}
        for row in self.qas:
            for candidate in [row["question"], *row["variants"]]:
                key = normalize(candidate)
                if not key:
                    continue
                self.qa_exact.setdefault(key, row)
                position = len(self.qa_entries)
                self.qa_entries.append((row, key))
                for term in set(terms(key)):
                    self.qa_postings.setdefault(term, []).append(position)
        self.lexicon: dict[str, dict] = {}
        # The Persian gloss is a lookup key too: a learner types «سیب», and the
        # taught row is filed under "apple". One reverse map, no extra rows.
        self.gloss_index: dict[str, dict] = {}
        for row in store.lexicon_rows():
            self.lexicon.setdefault(normalize(row["term"]), row)
            if row["gloss_fa"]:
                for piece in str(row["gloss_fa"]).replace("\u060c", ",").split(","):
                    key = normalize(piece)
                    if key:
                        self.gloss_index.setdefault(key, row)
        self.synonyms: dict[str, list[str]] = store.synonyms()
        # The other meanings of a taught word, keyed like the lexicon, and what
        # the register guide says about an expression. Both are read once at
        # load time; a message never queries them one by one.
        self.senses: dict[str, list[dict]] = {
            normalize(term): rows for term, rows in store.sense_map().items()}
        self.register_hints: dict[str, dict] = {
            normalize(term): row for term, row in store.register_hints().items()}
        self._register_terms = sorted(self.register_hints, key=len, reverse=True)
        self.vocab = self._vocabulary()
        # Fuzzy lookups are on the hot path (every candidate entity is tested
        # against the dictionary), so they are bucketed by first letter and
        # memoised. A 2,300-entry scan per candidate cost ~100ms a message.
        self._lookup_cache: dict[str, dict | None] = {}
        self._lex_by_first: dict[str, list[tuple[str, dict]]] = {}
        for term_key, row in self.lexicon.items():
            self._lex_by_first.setdefault(term_key[:1], []).append((term_key, row))

    # ------------------------------------------------------------ vocabulary
    def _vocabulary(self) -> set[str]:
        """Every plain word the KB knows, for the spelling repair."""
        vocab: set[str] = set()
        for chunk in self.chunks:
            vocab.update(chunk["tokens"])
            for variant in chunk["question_variants"]:
                vocab.update(terms(variant))
        for row in self.qas:
            vocab.update(terms(row["question"]))
            for variant in row["variants"]:
                vocab.update(terms(variant))
        for row in self.lexicon.values():
            vocab.update(terms(row["term"]))
            vocab.update(terms(row["gloss_fa"]))
        return vocab

    # ------------------------------------------------------------- canonical
    def canonical(self, text: str) -> tuple[dict | None, float]:
        """Tier 1: a written question that this message is asking.

        An exact written variant wins outright. Otherwise only the rows that
        share a content term are scored, and the best must clear the fuzzy
        gate - so a rephrasing is served and a merely *related* question is not.
        """
        key = normalize(text)
        if not key:
            return None, 0.0
        exact = self.qa_exact.get(key)
        if exact is not None:
            return exact, 100.0
        query_terms = set(terms(key))
        if not query_terms:
            return None, 0.0
        near: set[int] = set()
        for term in query_terms:
            near.update(self.qa_postings.get(term, ()))
        best: dict | None = None
        best_score = 0.0
        for position in sorted(near):
            row, candidate = self.qa_entries[position]
            score = self._canonical_score(key, candidate, query_terms)
            if score > best_score:
                best, best_score = row, score
        if best is None or best_score < CANONICAL_GATE:
            return None, best_score
        return best, best_score

    def canonical_exact(self, text: str) -> dict | None:
        """The written question this message *is*, or None.

        `canonical` also returns near matches, and a near match can score 100
        on term overlap ("what does right mean" and "Know your rights" share
        one content term). Only this method may be served verbatim without the
        more specific routes getting a look first.
        """
        key = normalize(text)
        return self.qa_exact.get(key) if key else None

    @staticmethod
    def _canonical_score(key: str, candidate: str, query_terms: set[str]) -> float:
        if candidate == key:
            return 100.0
        candidate_terms = set(terms(candidate))
        union = query_terms | candidate_terms
        jaccard = 100.0 * len(query_terms & candidate_terms) / len(union) if union else 0.0
        sequence = similarity(key, candidate) * 0.9
        score = max(jaccard, sequence)
        # A bare word is not a longer phrase that happens to contain it once
        # the stopwords are gone: "grammar" must not become "There is / There
        # are grammar". Typos keep their score because their raw length matches.
        raw_query, raw_candidate = raw_tokens(key), raw_tokens(candidate)
        if len(raw_query) <= 2 and len(raw_candidate) > len(raw_query) + 1:
            score = min(score, 60.0)
        return round(score, 2)

    # -------------------------------------------------------------- retrieval
    def search(self, query: str, *, module: str | None = None,
               access_level: str = "public", tags: tuple[str, ...] = (),
               k: int = 5, min_score: float = MIN_CONFIDENCE) -> list[Hit]:
        query_terms = terms(query)
        if not query_terms and not query.strip():
            return []
        allowed = [i for i, chunk in enumerate(self.chunks)
                   if chunk["access_level"] == access_level
                   and (not module or chunk["app_module"] == module)]
        if not allowed:
            return []
        # Embed the content terms, not the sentence: "what does spill the beans
        # mean" is a request about two words, and the framing words only dilute
        # the vector (the lexical side already drops them).
        query_vector = self.encoder.embed(" ".join(query_terms) or query)
        sparse_all = self.bm25.scores(query_terms)
        sparse_peak = max((sparse_all[i] for i in allowed), default=0.0) or 1.0
        needed_tags = {tag.lower() for tag in tags}
        query_set = set(query_terms)
        query_key = normalize(query)

        hits: list[Hit] = []
        for i in allowed:
            chunk = self.chunks[i]
            dense = self.encoder.cosine(query_vector, chunk["vector"])
            sparse = sparse_all[i] / sparse_peak
            boost = self._boost(chunk, query_set, needed_tags, module, query_key)
            score = min(1.0, DENSE_WEIGHT * dense + SPARSE_WEIGHT * sparse + boost)
            hits.append(Hit(chunk, round(dense, 4), round(sparse, 4),
                            round(boost, 4), round(score, 4)))

        hits.sort(key=lambda hit: (-hit.score, hit.chunk_id))
        # Two-stage: the union of the dense and lexical top-K, then the fused
        # ranking over that union. Keeps a single strong lexical match from
        # being buried by many mediocre ones.
        dense_top = {hit.chunk_id for hit in sorted(
            hits, key=lambda h: (-h.dense, h.chunk_id))[:self.k_dense]}
        sparse_top = {hit.chunk_id for hit in sorted(
            hits, key=lambda h: (-h.sparse, h.chunk_id))[:self.k_sparse]}
        union = dense_top | sparse_top
        fused = [hit for hit in hits if hit.chunk_id in union]
        fused.sort(key=lambda hit: (-hit.score, hit.chunk_id))
        return [hit for hit in fused[:k] if hit.score >= min_score]

    def _boost(self, chunk: dict, query_set: set[str],
               needed_tags: set[str], module: str | None,
               query_key: str = "") -> float:
        """Small, bounded, explainable adjustments - never enough to rescue a
        chunk the two rankers both ignored."""
        boost = 0.0
        boost += min(0.04, 0.01 * int(chunk.get("priority") or 0))
        title_terms = set(terms(chunk["title"]))
        if title_terms and query_set:
            boost += 0.10 * len(title_terms & query_set) / len(title_terms)
            # The whole question is the section's title: an exact "vowels" is
            # not a weak guess, and without this it sat two points under the gate.
            if query_set <= title_terms:
                boost += 0.12
        chunk_tags = {str(tag).lower() for tag in chunk.get("tags") or []}
        if needed_tags and chunk_tags:
            boost += min(0.06, 0.03 * len(needed_tags & chunk_tags))
        if module and chunk["app_module"] == module:
            boost += 0.04
        for variant in chunk.get("question_variants") or []:
            if query_set and query_set.issubset(set(terms(variant))):
                boost += 0.06
                break
        # A quoted phrase that appears verbatim in the section is the strongest
        # lexical evidence there is ("spill the beans" inside the idiom bank).
        if len(query_key.split()) >= 2 and query_key in normalize(
                chunk["title"] + " " + chunk["text"]):
            boost += 0.12
        return round(boost, 4)

    # --------------------------------------------------------------- lexicon
    def lookup_term(self, word: str) -> dict | None:
        key = normalize(word)
        if key in self._lookup_cache:
            return self._lookup_cache[key]
        found = self._lookup_uncached(key)
        self._lookup_cache[key] = found
        return found

    def _lookup_uncached(self, key: str) -> dict | None:
        if key in self.lexicon:
            return self.lexicon[key]
        if key in self.gloss_index:
            return self.gloss_index[key]
        # "apples" for "apple", "the last straw" for "last straw"
        stripped = key
        for prefix in ("the ", "a ", "an "):
            if stripped.startswith(prefix):
                stripped = stripped[len(prefix):]
        if stripped in self.lexicon:
            return self.lexicon[stripped]
        if stripped in self.gloss_index:
            return self.gloss_index[stripped]
        # Fuzzy only for something shaped like a word or a short phrase: a
        # whole sentence is never a misspelling of a dictionary headword.
        if not stripped or len(stripped) > 24 or len(stripped.split()) > 2:
            return None
        best, best_score, runner_up = None, 0.0, 0.0
        for term_key, row in sorted(self._lex_by_first.get(stripped[:1], ())):
            if abs(len(term_key) - len(stripped)) > 3:
                continue
            score = similarity(stripped, term_key)
            if score >= 92 and score > best_score:
                runner_up = best_score
                best, best_score = row, score
            elif score > runner_up:
                runner_up = score
        # A correction has to be clearly better than the next candidate. "rit"
        # is close to both "right" and "write"; silently choosing the first
        # would turn a typo into a confident wrong answer, so it stays a miss.
        if best is None or best_score - runner_up < 4:
            return None
        return best

    def senses_for(self, word: str) -> list[dict]:
        return self.senses.get(normalize(word)) or []

    def register_hint(self, word: str) -> dict | None:
        return self.register_hints.get(normalize(word))

    def register_subject(self, text: str) -> dict | None:
        """The longest guide entry named in a message, if any.

        Longest first, so "no worries" is not matched as "worries" or "no".
        """
        key = normalize(text)
        for term in self._register_terms:
            if re.search(r"(?<![\w])" + re.escape(term) + r"(?![\w])", key):
                return self.register_hints[term]
        return None

    def synonyms_for(self, word: str) -> list[str]:
        key = normalize(word)
        out = list(self.synonyms.get(key) or [])
        for term, expansions in self.synonyms.items():
            if key in [normalize(item) for item in expansions] and term not in out:
                out.append(term)
        return out[:8]

    def stats(self) -> dict:
        return {"chunks": len(self.chunks), "qa": len(self.qas),
                "lexicon": len(self.lexicon), "synonyms": len(self.synonyms),
                "vocab": len(self.vocab)}
