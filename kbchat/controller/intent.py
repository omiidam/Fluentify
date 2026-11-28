"""Intent classification without a model: rules first, a centroid as backup.

Rules decide every intent that has a stable surface form ("thanks", "bye",
"what can you do"), because those must never be mis-routed by a similarity
score. Whatever the rules do not claim is scored against one centroid per
intent built from the written Q/A questions in the knowledge base - a
nearest-centroid classifier over idf-weighted terms, which is the scikit-learn
`Naive Bayes / SVM on TF-IDF` step of the brief with no dependency, no training
run and a result that cannot drift between processes.

The classifier's output is a *routing hint*: what module to filter on, which
template family to use, and which fallback ladder branch applies. It is never
allowed to decide the answer.
"""

import math
import re

from ..text import terms

RULES: list[tuple[str, re.Pattern]] = [
    ("greeting", re.compile(
        r"^(?:hi|hello|hey|yo|salam|سلام|درود)\b|^(?:good (?:morning|evening|afternoon))\b",
        re.I)),
    ("thanks", re.compile(r"\b(?:thanks|thank you|cheers|mer30|مرسی|ممنون|سپاس)\b", re.I)),
    ("goodbye", re.compile(r"\b(?:bye|goodbye|see you|خداحافظ|بدرود)\b", re.I)),
    ("help", re.compile(
        r"^(?:help|/help|\?)\s*$|what can you do|how do you work|"
        r"چه کار(?:هایی)? میتونی|چه کاری میتونی|کمک", re.I)),
    ("joke", re.compile(r"\b(?:joke|jokes|funny|pun|riddle)\b|جوک|لطیفه|خنده‌دار", re.I)),
    ("app", re.compile(
        r"\b(?:app|fluentify|offline|password|sign ?in|sign ?up|account|"
        r"certificate|quiz|reset|delete my|download|install|apk|kids|child|"
        r"level check|assessment|streak|seed|sticker)\b|"
        r"برنامه|اپلیکیشن|حساب|رمز|گواهی|نصب|کودک", re.I)),
    ("pronunciation", re.compile(
        r"\b(?:pronounce|pronunciation|ipa|stress|syllable|phonetic)\b|"
        r"تلفظ|هجا", re.I)),
    ("lookup", re.compile(
        r"\b(?:define|definition|meaning|translate|synonym|antonym|opposite|"
        r"examples? (?:with|of)|forms? of)\b|معنی|ترجمه|مترادف|متضاد", re.I)),
    ("slang", re.compile(r"\b(?:slang|informal|casual|street|texting)\b|عامیانه|خودمانی", re.I)),
    ("idiom", re.compile(r"\b(?:idiom|proverb|expression|saying)\b|اصطلاح|ضرب المثل", re.I)),
    ("grammar", re.compile(
        r"\b(?:grammar|tense|present|past|future|conditional|passive|"
        r"clause|article|preposition|verb|noun|adjective)\b|گرامر|دستور|زمان", re.I)),
    ("phrases", re.compile(r"\b(?:sentences?|phrases?|say it|how do i say)\b|جمله|عبارت", re.I)),
]

# module per intent, used as a metadata filter hint - never as a hard filter,
# because "past tense of go" is grammar and a word lookup at the same time.
MODULE_HINT = {
    "app": "app",
    "pronunciation": "phonetics",
    "grammar": "grammar",
    "phrases": "phrases",
    "slang": "slang",
    "idiom": "idioms",
    "joke": "jokes",
    "lookup": "vocabulary",
}


class IntentClassifier:
    def __init__(self, qas: list[dict]):
        self.centroids: dict[str, dict[str, float]] = {}
        docs: dict[str, list[list[str]]] = {}
        for row in qas:
            docs.setdefault(row["intent"] or "lookup", []).append(
                terms(" ".join([row["question"], *row["variants"]])))
        df: dict[str, int] = {}
        for buckets in docs.values():
            for doc in buckets:
                for term in set(doc):
                    df[term] = df.get(term, 0) + 1
        total = max(1, len(qas))
        self.idf = {term: math.log(1 + total / (1 + count)) for term, count in df.items()}
        for intent, buckets in docs.items():
            centroid: dict[str, float] = {}
            for doc in buckets:
                for term in set(doc):
                    centroid[term] = centroid.get(term, 0.0) + self.idf.get(term, 1.0)
            norm = math.sqrt(sum(value * value for value in centroid.values())) or 1.0
            self.centroids[intent] = {term: value / norm for term, value in centroid.items()}

    def classify(self, normalized) -> tuple[str, float]:
        """(intent, rule_confidence). Rules win; the centroid breaks ties."""
        for intent, pattern in RULES:
            if pattern.search(normalized.text):
                return intent, 1.0
        vector = {term: self.idf.get(term, 1.0) for term in normalized.all_terms}
        norm = math.sqrt(sum(value * value for value in vector.values())) or 1.0
        best, best_score = "unknown", 0.0
        for intent, centroid in self.centroids.items():
            score = sum(value * centroid.get(term, 0.0) for term, value in vector.items()) / norm
            if score > best_score:
                best, best_score = intent, score
        return (best, round(best_score, 3)) if best_score >= 0.20 else ("unknown", round(best_score, 3))

    def modules(self) -> list[str]:
        return sorted(self.centroids)
