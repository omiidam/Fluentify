"""Session memory - the only reason a follow-up question can be answered.

Without it, "its opposite?" is a dictionary miss. With it, the word being
discussed is a slot carried across turns, and the Controller can rewrite the
follow-up into a complete question before retrieval runs.

Slots are deliberately few and named: `word`, `topic`, `level`, `module`,
`last_chunk`. Anything else belongs in the turn log, not in the answer path.
"""

import json

FOLLOWUP_TERMS = {
    "it", "its", "it's", "that", "this", "those", "them", "they", "same",
    "more", "again", "else", "another", "opposite", "synonym", "example",
    "examples", "sentence", "sentences", "meaning", "pronounce", "form",
    "forms", "plural", "past",
}
FOLLOWUP_FA = {
    "بیشتر", "باز", "دوباره", "دیگه", "دیگر", "متضاد", "مترادف", "مثال",
    "جمله", "معنی", "تلفظ", "اون", "این", "همون", "همین", "جمع", "ماضی",
}
MAX_TURNS = 12

# Words that frame a follow-up without being content of their own.
FRAME_WORDS = {
    "a", "an", "the", "of", "for", "with", "to", "in", "on", "about",
    "me", "my", "you", "your", "it", "is", "are", "was", "be", "do",
    "does", "can", "could", "would", "please", "tell", "show", "give",
    "and", "or", "this", "that", "same", "word", "one", "more", "again",
    "از", "به", "با", "برای", "این", "اون", "هم", "رو", "را", "بگو",
}


class Memory:
    def __init__(self, store, session_id: str = "local"):
        self.store = store
        self.session_id = session_id
        self.slots = store.session_slots(session_id)
        self.turns: list[dict] = []

    def get(self, key: str, default=None):
        return self.slots.get(key, default)

    def set(self, **slots) -> None:
        for key, value in slots.items():
            if value:
                self.slots[key] = value
        self.store.save_session(self.session_id, self.slots)

    def remember_turn(self, query: str, intent: str, answer_ids: list) -> None:
        self.turns.append({"query": query, "intent": intent,
                           "answer_ids": list(answer_ids)})
        self.turns = self.turns[-MAX_TURNS:]

    def is_followup(self, text: str) -> bool:
        """A short question that leans on the previous turn.

        It must *not* bring content of its own: "sentence with spill the beans"
        contains "sentence", but it is a new question about a named idiom, and
        rewriting it into "examples with <last word>" would answer the previous
        turn again.
        """
        words = [w.strip(".,!?") for w in str(text or "").lower().split()]
        words = [w for w in words if w]
        if not words or len(words) > 6:
            return False
        if not any(w in FOLLOWUP_TERMS or w in FOLLOWUP_FA for w in words):
            return False
        content = [w for w in words
                   if w not in FOLLOWUP_TERMS and w not in FOLLOWUP_FA
                   and w not in FRAME_WORDS]
        return not content

    def rewrite(self, text: str) -> str:
        """Turn a follow-up into a question that stands on its own.

        Only the slots that exist are used, so an unknown follow-up is left
        exactly as the learner typed it and simply takes the fallback path.
        """
        if not self.is_followup(text):
            return text
        word = self.get("word")
        topic = self.get("topic")
        lowered = str(text or "").lower()
        wants_examples = "example" in lowered or "sentence" in lowered or "مثال" in lowered or "جمله" in lowered
        wants_opposite = "opposite" in lowered or "متضاد" in lowered
        wants_synonym = "synonym" in lowered or "مترادف" in lowered
        wants_more = "more" in lowered or "بیشتر" in lowered or "another" in lowered
        if word and wants_opposite:
            return f"opposite of {word}"
        if word and wants_synonym:
            return f"synonyms of {word}"
        if word and wants_examples:
            return f"examples with {word}"
        if word and wants_more:
            return f"tell me more about {word}"
        if topic and (wants_more or "its" in lowered):
            return f"tell me more about {topic}"
        return text

    def as_dict(self) -> dict:
        return dict(self.slots)

    def dumps(self) -> str:
        return json.dumps(self.slots, ensure_ascii=False, sort_keys=True)
