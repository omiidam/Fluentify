"""The pipeline orchestrator: the only place that decides what to answer.

    normalize -> classify -> canonical -> lexicon -> hybrid -> gate -> fallback
              -> template assembly -> contract reply -> log

Two rules hold everywhere in this file:

* Nothing is written here that the knowledge base did not supply. If no path
  produces a citation, the fallback ladder runs.
* Every branch writes the same contract, so the View never needs to know which
  route answered.
"""

import re
import time

from ..contract import MAX_ALTERNATIVES, MIN_CONFIDENCE, Reply
from ..model.embed import load_encoder
from ..model.memory import Memory
from ..model.retriever import Retriever
from ..model.templates import Templates
from ..text import clip, fa_gloss_match, terms
from .entities import extract
from .intent import MODULE_HINT, IntentClassifier
from .normalize import Normalizer
from .safety import check as safety_check

MODULE_ORDER = ("app", "phonetics", "grammar", "phrases", "slang", "idioms",
                "vocabulary", "listening", "register", "daily", "books")

# A message that asks what a word means, as opposed to one that mentions a
# word while asking for a lesson. Only the first kind is sent to the
# structured word entry before the fuzzy question match, because the entry is
# the better teacher there.
DEFINITION_SHAPED = re.compile(
    r"\b(?:define|definition|meaning|translate|what does|what is|what's|"
    r"معنی|یعنی|ترجمه)\b|\bچیه\b|\bچیست\b", re.I)

FORMALITY_SHAPED = re.compile(
    r"\b(?:formal|informal|casual|register|polite)\b|"
    r"رسمی|غیررسمی|غیر\s+رسمی|محاوره|خودمانی", re.I)

# "difference between X and Y" and its Persian shape. The pair is only used
# when both sides are words the knowledge base actually holds; a comparison it
# cannot support is not attempted.
CONTRAST_PATTERNS = (
    re.compile(r"difference\s+(?:between|of)\s+(?P<a>.+?)\s+(?:and|or|vs\.?|versus)\s+(?P<b>.+)$", re.I),
    re.compile(r"(?:compare|contrast)\s+(?P<a>.+?)\s+(?:and|with|to)\s+(?P<b>.+)$", re.I),
    re.compile(r"(?P<a>.+?)\s+(?:vs\.?|versus)\s+(?P<b>.+)$", re.I),
    re.compile(r"(?:فرق|تفاوت)\s*(?:بین)?\s*(?P<a>.+?)\s+(?:و|با)\s+(?P<b>.+)$"),
)
CONTRAST_TAIL = re.compile(
    r"\s*(?:[?.!،,؛;:\"'`“”«»]|چیه|چیست|یعنی چی|به انگلیسی|رو بگو|بگو|"
    r"mean|means|in english)\s*$", re.I)


class Router:
    def __init__(self, store, *, encoder: str = "hashing",
                 gate: float = MIN_CONFIDENCE, templates: Templates | None = None):
        self.store = store
        self.encoder_name = encoder
        self.encoder = load_encoder(encoder)
        self.retriever = Retriever(store, self.encoder)
        self.normalizer = Normalizer(self.retriever.vocab, self.retriever.synonyms)
        self.intent = IntentClassifier(self.retriever.qas)
        self.templates = templates or Templates.load()
        self.gate = gate

    # ------------------------------------------------------------------ api
    def answer(self, message: str, *, session_id: str = "local",
               module: str | None = None, access_level: str = "public",
               tags: tuple[str, ...] = ()) -> Reply:
        started = time.perf_counter()
        memory = Memory(self.store, session_id)
        original = str(message or "")
        verdict = safety_check(original)
        if verdict.blocked:
            reply = self._refuse(verdict.reason)
            reply.latency_ms = (time.perf_counter() - started) * 1000
            reply.normalized = verdict.clean.lower().strip()
            self.store.log_turn(
                session_id=session_id, query=verdict.clean, normalized="",
                intent=reply.intent, route=reply.route, answer_ids=[],
                confidence=0.0, fallback=True, latency_ms=reply.latency_ms)
            return reply
        rewritten = memory.rewrite(original)
        normalized = self.normalizer.run(rewritten)
        intent, rule_score = self.intent.classify(normalized)

        def is_known(term: str) -> bool:
            # lookup_term already covers the exact, gloss and fuzzy cases.
            return self.retriever.lookup_term(term) is not None

        entities = extract(original, is_known)
        if entities.word is None and rewritten != original:
            entities = extract(rewritten, is_known)

        hint = module or entities.module or MODULE_HINT.get(intent)
        followup = rewritten != original
        reply = self._route(normalized, intent, entities, memory, hint,
                            access_level, tags, followup)

        reply.latency_ms = (time.perf_counter() - started) * 1000
        reply.normalized = normalized.text
        reply.lang = normalized.lang
        memory.remember_turn(original, reply.intent, reply.source_chunk_ids)
        self.store.log_turn(
            session_id=session_id, query=verdict.clean, normalized=normalized.text,
            intent=reply.intent, route=reply.route,
            answer_ids=list(reply.source_chunk_ids), confidence=reply.confidence,
            fallback=reply.fallback_used, latency_ms=reply.latency_ms)
        return reply

    # --------------------------------------------------------------- routing
    def _route(self, normalized, intent, entities, memory, hint, access_level,
               tags, followup: bool = False) -> Reply:
        if not normalized.text:
            return self._fallback(normalized, intent, entities, memory, [], 0.0,
                                  empty=True)

        small = self._smalltalk(normalized, intent, entities)
        if small is not None:
            return small

        canonical, score = self.retriever.canonical(normalized.text)
        exact = self.retriever.canonical_exact(normalized.text)
        if canonical is None and entities.word:
            # "define apple" is canonicalised by the lexicon, not by a written
            # question: rewrite once and see whether a written question exists
            # for exactly that word.
            canonical, score = self.retriever.canonical(f"define {entities.word}")
            exact = exact or self.retriever.canonical_exact(f"define {entities.word}")
        # An exact written question always wins: it is the one path that may be
        # served verbatim. A merely similar one has to wait until the more
        # specific routes below have had their chance.
        if exact is not None and exact["access_level"] == access_level:
            return self._from_canonical(exact, 100.0, entities, memory)

        # A formality question about an expression the register guide lists is
        # answered from that guide. This is what turns "is gonna formal" from a
        # miss into a written answer.
        register = self._register(normalized, memory)
        if register is not None:
            return register

        # "difference between X and Y", when the base holds both words but no
        # written contrast for the pair: show both entries side by side rather
        # than pretend to an explanation that is not written anywhere.
        pair = self._contrast_pair(normalized.text)
        if pair is not None:
            return self._contrast(*pair, memory)

        # A definition-shaped question about a taught word belongs to the
        # structured entry, not to a lesson that merely mentions the word.
        # ("what does right mean" used to land on the legal-rights word list.)
        if entities.word and DEFINITION_SHAPED.search(normalized.text):
            lexicon = self._lexicon(normalized, entities, memory, followup)
            if lexicon is not None:
                return lexicon

        if canonical is not None and canonical["access_level"] == access_level:
            return self._from_canonical(canonical, score, entities, memory)

        lexicon = self._lexicon(normalized, entities, memory, followup)
        if lexicon is not None:
            return lexicon

        return self._retrieve(normalized, intent, entities, memory, hint,
                              access_level, tags)

    def _refuse(self, reason: str) -> Reply:
        """A written refusal, flagged as a fallback and citing nothing."""
        template = "safety.pii" if reason == "pii" else "safety.injection"
        answer = self.templates.render(template)
        return Reply(answer=answer, source_chunk_ids=[], confidence=0.0,
                     intent="refusal",
                     next_actions=["what can you do", "define busy",
                                   "is Fluentify offline"],
                     fallback_used=True, route="refusal")

    # ------------------------------------------------------------- smalltalk
    def _smalltalk(self, normalized, intent, entities) -> Reply | None:
        voice = {
            "greeting": "smalltalk.greeting",
            "thanks": "smalltalk.thanks",
            "goodbye": "smalltalk.goodbye",
            "help": "smalltalk.help",
        }.get(intent)
        if not voice:
            return None
        answer = self.templates.render(voice)
        if not answer:
            return None
        actions = ["what can you do", "simple present", "define apple"]
        if intent == "help":
            counts = self.retriever.stats()
            answer = self.templates.render(
                "smalltalk.help", words=f"{counts['lexicon']:,}",
                chunks=f"{counts['chunks']:,}", questions=f"{counts['qa']:,}")
        return Reply(answer=answer, source_chunk_ids=[], confidence=0.95,
                     intent=intent, next_actions=actions, fallback_used=False,
                     route="smalltalk")

    # --------------------------------------------------------------- tier 1
    def _from_canonical(self, row: dict, score: float, entities, memory) -> Reply:
        body = self.templates.render("answer.canonical", answer=row["answer"],
                                     title=row["question"])
        confidence = min(0.99, 0.90 + 0.09 * (score - 85.0) / 15.0)
        memory.set(word=entities.word or memory.get("word"),
                   topic=row["question"], module=row["app_module"])
        citation = row["chunk_id"] or row["faq_id"]
        return Reply(answer=body or row["answer"], source_chunk_ids=[citation],
                     confidence=round(confidence, 4), intent=row["intent"],
                     next_actions=self._actions(row["app_module"], entities.word),
                     fallback_used=False, faq_id=row["faq_id"],
                     route="canonical")

    # -------------------------------------------------------- structured tier
    def _lexicon(self, normalized, entities, memory, followup: bool = False) -> Reply | None:
        # A word named in *this* message, or - for a follow-up only - the word
        # the conversation is already about. Without that split, one lookup
        # would answer every later question with the same word.
        word = entities.word or (memory.get("word") if followup else None)
        if not word:
            return None
        row = self.retriever.lookup_term(word)
        if row is None:
            return None
        text = normalized.text
        wants_synonyms = any(token in text for token in
                             ("synonym", "مترادف", "هم معنی", "هممعنی"))
        wants_opposites = any(token in text for token in ("antonym", "opposite", "متضاد"))
        if wants_synonyms or wants_opposites:
            related = self.retriever.synonyms_for(row["term"])
            if related:
                body = self.templates.render(
                    "answer.synonyms", word=row["term"], items=related)
                memory.set(word=row["term"])
                return Reply(answer=body, source_chunk_ids=[row["chunk_id"] or row["term"]],
                             confidence=0.88, intent="lookup",
                             next_actions=[f"examples with {row['term']}",
                                           f"define {row['term']}"],
                             fallback_used=False, route="lexicon")
            body = self.templates.render("answer.synonyms.none", word=row["term"])
            return Reply(answer=body, source_chunk_ids=[], confidence=0.35,
                         intent="lookup", next_actions=[f"define {row['term']}"],
                         fallback_used=True, route="fallback")
        term = row["term"]
        senses = self.retriever.senses_for(term)
        body = ""
        confidence = 0.86
        if len(senses) > 1 and fa_gloss_match(row["gloss_fa"], senses[0]["fa"]):
            # An ambiguous word is answered with its senses, not with whichever
            # one the row happened to be filed under. The lesson's sense is
            # first; the others follow because the dictionary holds them for
            # this word too.
            lines = []
            for position, sense in enumerate(senses[:3], 1):
                head = f"{position}. "
                if sense["pos"]:
                    head += f"_{sense['pos']}_ — "
                line = head + clip(sense["definition"], 260)
                if sense["fa"]:
                    line += f"\n   {sense['fa']}"
                if sense["example"]:
                    line += f"\n   _{sense['example']}_"
                lines.append(line)
            body = self.templates.render(
                "answer.senses", word=term, gloss=row["gloss_fa"],
                senses=lines, level=row["level"], count=len(senses))
            confidence = 0.88
        elif senses and row["gloss_fa"] \
                and not fa_gloss_match(row["gloss_fa"], senses[0]["fa"]):
            # The dictionary entry is a different sense from the one Fluentify
            # teaches ("right" as a legal entitlement, not "correct"). Say so
            # instead of presenting the wrong sense as the meaning.
            other = clip(senses[0]["fa"] or senses[0]["definition"], 120)
            note = (f"The dictionary sense on file for **{term}** is «{other}», "
                    f"which is not the lesson's meaning «{row['gloss_fa']}», so "
                    "it is not shown here as the definition.")
            body = self.templates.render(
                "answer.lexicon", word=term, gloss=row["gloss_fa"],
                definition="", example=row["example"], level=row["level"],
                note=note)
        else:
            body = self.templates.render(
                "answer.lexicon", word=term, gloss=row["gloss_fa"],
                definition=clip(row["definition"], 320), example=row["example"],
                level=row["level"], note="")
        if not body:
            return None
        memory.set(word=term, module=row["module"])
        return Reply(answer=body, source_chunk_ids=[row["chunk_id"] or term],
                     confidence=confidence, intent="lookup",
                     next_actions=[f"synonyms of {term}",
                                   f"examples with {term}"],
                     fallback_used=False, route="lexicon")

    # -------------------------------------------------------------- register
    def _register(self, normalized, memory) -> Reply | None:
        if not FORMALITY_SHAPED.search(normalized.text):
            return None
        hint = self.retriever.register_subject(normalized.text)
        if hint is None:
            return None
        labels = {"formal": "formal", "consultative": "everyday",
                  "casual": "casual"}
        used = [labels.get(item, item) for item in hint["registers"]]
        banned = [labels.get(item, item) for item in hint["avoided"]]
        if used and banned:
            verdict = f"{' and '.join(used)} English — not {' or '.join(banned)}"
        elif used:
            verdict = f"{' and '.join(used)} English"
        else:
            verdict = f"not {' or '.join(banned)} English"
        body = self.templates.render("answer.register", word=hint["term"],
                                     verdict=verdict, note=hint["note"])
        citations = list(dict.fromkeys(
            f"register:{item}" for item in (hint["registers"] or hint["avoided"])))
        memory.set(module="register")
        return Reply(answer=body, source_chunk_ids=citations[:2],
                     confidence=0.90, intent="register",
                     next_actions=["register formal", "register casual",
                                   "what can you do"],
                     fallback_used=False, route="register")

    # -------------------------------------------------------------- contrast
    def _contrast_pair(self, message: str) -> tuple[dict, dict] | None:
        text = str(message or "").strip()
        for pattern in CONTRAST_PATTERNS:
            match = pattern.search(text)
            if not match:
                continue
            sides = []
            for side in (match.group("a"), match.group("b")):
                cleaned = CONTRAST_TAIL.sub("", side)
                cleaned = cleaned.strip(" \"'`“”«»،,.:;!?")
                if cleaned.lower().startswith(("the ", "a ", "an ")):
                    cleaned = cleaned.split(" ", 1)[1]
                sides.append(cleaned)
            rows = [self.retriever.lookup_term(side) for side in sides]
            if all(rows) and rows[0]["term"] != rows[1]["term"]:
                return rows[0], rows[1]
        return None

    def _contrast(self, first: dict, second: dict, memory) -> Reply:
        body = self.templates.render(
            "answer.difference",
            word_a=first["term"], gloss_a=first["gloss_fa"] or "—",
            definition_a=clip(first["definition"], 240),
            example_a=first["example"],
            word_b=second["term"], gloss_b=second["gloss_fa"] or "—",
            definition_b=clip(second["definition"], 240),
            example_b=second["example"],
            note=("The knowledge base holds both words but has no written "
                  "contrast for this pair, so this is what it records for each "
                  "— not a comparison it did not make."))
        memory.set(word=second["term"], module=second["module"])
        citations = list(dict.fromkeys(
            row["chunk_id"] or row["term"] for row in (first, second)))
        return Reply(answer=body, source_chunk_ids=citations, confidence=0.82,
                     intent="lookup",
                     next_actions=[f"define {first['term']}",
                                   f"define {second['term']}",
                                   "what can you do"],
                     fallback_used=False, route="contrast")

    # --------------------------------------------------------------- tier 2
    def _retrieve(self, normalized, intent, entities, memory, hint,
                  access_level, tags) -> Reply:
        # Search the subject of the question, not the framing around it.
        query = entities.phrase or normalized.text
        candidates = self.retriever.search(query, module=hint,
                                           access_level=access_level, tags=tags,
                                           k=5, min_score=0.0)
        if not candidates and hint:
            # The hint is a hint. A module filter that starves the result is
            # dropped before the fallback is reached.
            candidates = self.retriever.search(query, module=None,
                                               access_level=access_level,
                                               tags=tags, k=5, min_score=0.0)
        hits = [hit for hit in candidates if hit.score >= self.gate]
        if not hits and hint:
            # The module hint is a hint: if nothing in that module clears the
            # gate, ask the whole knowledge base before falling back.
            wider = self.retriever.search(query, module=None,
                                          access_level=access_level, tags=tags,
                                          k=5, min_score=0.0)
            if wider and (not candidates or wider[0].score > candidates[0].score):
                candidates = wider
                hits = [hit for hit in candidates if hit.score >= self.gate]
        retrieved = [hit.chunk_id for hit in candidates]
        if not hits:
            # Nothing cleared the gate: report the best score honestly rather
            # than a flat zero, and offer the nearest written questions.
            best = candidates[0].score if candidates else 0.0
            return self._fallback(normalized, intent, entities, memory, retrieved,
                                  best)
        top = hits[0]
        # A hit that only just cleared the gate is offered as the closest match
        # rather than asserted as the answer.
        if top.score < 0.62:
            answer = self.templates.render(
                "answer.chunk.weak", title=top.title, text=top.text,
                confidence=f"{top.score:.2f}")
        else:
            answer = self.templates.render("answer.chunk", title=top.title,
                                           text=top.text)
        citations = [top.chunk_id]
        secondary = [hit for hit in hits[1:]
                     if top.score >= 0.62 and top.score - hit.score <= 0.02]
        if secondary:
            extra = secondary[0]
            answer = self.templates.render(
                "answer.chunk.related", title=top.title, text=top.text,
                also_title=extra.title, also_text=extra.text)
            citations.append(extra.chunk_id)
        memory.set(topic=top.title, module=top.chunk["app_module"])
        reply = Reply(answer=answer, source_chunk_ids=citations,
                      confidence=top.score, intent=intent,
                      next_actions=self._actions(top.chunk["app_module"],
                                                 entities.word),
                      fallback_used=False, route="retrieval")
        reply.retrieved = retrieved
        return reply

    # ------------------------------------------------------------- fallback
    def _fallback(self, normalized, intent, entities, memory, retrieved,
                  score, empty: bool = False) -> Reply:
        if empty:
            answer = self.templates.render("fallback.empty")
            return Reply(answer=answer, source_chunk_ids=[], confidence=0.0,
                         intent="unknown",
                         next_actions=["what can you do", "define apple"],
                         fallback_used=True, route="fallback")
        options = self._nearest_questions(normalized.text)
        hint = ""
        if entities.word:
            hint = self.templates.render("fallback.hint", word=entities.word)
        answer = self.templates.render("fallback.clarify", options=options,
                                       hint=hint)
        confidence = round(min(score, self.gate), 4)
        reply = Reply(answer=answer, source_chunk_ids=[], confidence=confidence,
                      intent=intent or "unknown",
                      next_actions=["what can you do", "simple present",
                                    "define apple"],
                      fallback_used=True, route="fallback")
        reply.alternatives = [{"question": option} for option in options]
        reply.retrieved = list(retrieved)
        return reply

    def _nearest_questions(self, text: str) -> list[str]:
        """Three written questions the learner may have meant, best first."""
        from ..text import similarity as ratio  # local: keeps the import table short

        query_terms = set(terms(text))
        scored: list[tuple[float, str]] = []
        for row in self.retriever.qas:
            overlap = len(query_terms & set(terms(row["question"])))
            fuzzy = ratio(text, row["question"]) / 100
            scored.append((overlap * 0.5 + fuzzy, row["question"]))
        scored.sort(key=lambda pair: (-pair[0], pair[1]))
        seen, out = set(), []
        for _, question in scored:
            if question in seen:
                continue
            seen.add(question)
            out.append(question)
            if len(out) == MAX_ALTERNATIVES:
                break
        return out

    # --------------------------------------------------------------- helpers
    def _actions(self, module: str, word: str | None) -> list[str]:
        base = ["what can you do"]
        if word:
            return [f"examples with {word}", f"synonyms of {word}", *base]
        follow = {
            "grammar": "simple present",
            "phrases": "travel sentences",
            "vocabulary": "what are the colors",
            "phonetics": "pronunciation",
            "listening": "listening A1",
            "slang": "slang",
            "idioms": "idioms",
            "app": "is it offline",
            "books": "books",
            "daily": "daily english",
        }.get(module)
        return [follow, *base] if follow else base
