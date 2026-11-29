"""Text handling shared by every layer.

Nothing here reaches for a model: the folds, the stopword list, the light
stemmer and the character n-grams are the whole of the "understanding" the
pipeline gets, and each one is deterministic, so the same message always
produces the same terms and therefore the same answer.
"""

import re
import unicodedata
from difflib import SequenceMatcher

FA_SCRIPT = re.compile(r"[\u0600-\u06FF]")
EN_SCRIPT = re.compile(r"[A-Za-z]")

# Persian is typed with the Arabic yeh/kaf as often as the Persian ones, and a
# phone keyboard pastes bidi marks and ZWNJ where a space belongs. Folding them
# is not cosmetic: "می‌خواهم" and "میخواهم" have to be one term.
FA_FOLD = str.maketrans({
    "ي": "ی", "ك": "ک", "ۀ": "ه", "ة": "ه", "أ": "ا", "إ": "ا", "ؤ": "و",
    "\u200c": " ", "\u200d": " ", "\u200e": " ", "\u200f": " ", "\u0640": "",
})
DIACRITICS = re.compile(r"[\u064b-\u0652\u0670\u0654]")
APOSTROPHES = str.maketrans({"\u2019": "'", "\u2018": "'", "`": "'", "\u00b4": "'"})

EN_STOP = {
    "a", "an", "the", "and", "or", "but", "if", "then", "than", "so", "as",
    "at", "by", "for", "from", "in", "into", "of", "on", "to", "with",
    "is", "am", "are", "was", "were", "be", "been", "being", "do", "does",
    "did", "have", "has", "had", "i", "me", "my", "mine", "we", "us", "our",
    "you", "your", "yours", "he", "him", "his", "she", "her", "hers", "it",
    "its", "they", "them", "their", "this", "that", "these", "those", "there",
    "here", "what", "which", "who", "whom", "whose", "when", "where", "why",
    "how", "can", "could", "would", "should", "will", "shall", "may", "might",
    "must", "not", "no", "yes", "please", "just", "very", "really", "also",
    "about", "some", "any", "all", "more", "most", "much", "many", "other",
    "tell", "say", "said", "give", "want", "need", "know", "let", "get",
    "explain", "meaning", "mean", "means", "definition", "define", "translate",
    "word", "words", "sentence", "sentences", "example", "examples", "using",
    "use", "used", "different", "difference", "between", "vs", "versus",
}

FA_STOP = {
    "و", "یا", "که", "را", "به", "از", "در", "با", "برای", "تا", "هم", "این",
    "اون", "آن", "است", "هست", "بود", "شد", "می", "نمی", "چه", "چی", "چیه",
    "چیست", "کدام", "کجا", "کی", "چطور", "چگونه", "چرا", "من", "تو", "او",
    "ما", "شما", "آنها", "اونها", "خودم", "خودت", "لطفا", "لطفاً", "بگو",
    "بگم", "بگید", "بگین", "بگویید", "معنی", "ترجمه", "کلمه", "واژه", "جمله",
    "مثال", "های", "ها", "ی", "ای", "یک", "دو", "خیلی", "بیشتر", "دیگه",
    "دیگر", "همه", "تمام", "میخوام", "می‌خوام", "میخواهم",
}

VOWELS = set("aeiouy")


def fold_fa(text: str) -> str:
    """One spelling for Persian: no ZWNJ, no Arabic yeh/kaf, no harakat."""
    return DIACRITICS.sub("", str(text or "").translate(FA_FOLD))


def normalize(text: str) -> str:
    """Case, apostrophes, Persian spelling, whitespace. Not tokenization."""
    text = str(text or "").translate(APOSTROPHES)
    text = unicodedata.normalize("NFKC", text)
    text = fold_fa(text)
    text = re.sub(r"\s+", " ", text)
    return text.strip().lower()


def detect_lang(text: str) -> str:
    """'fa' when the message carries Persian letters, else 'en'."""
    return "fa" if FA_SCRIPT.search(str(text or "")) else "en"


def mixed_scripts(text: str) -> bool:
    text = str(text or "")
    return bool(FA_SCRIPT.search(text) and EN_SCRIPT.search(text))


def raw_tokens(text: str) -> list[str]:
    """Words and digits, Persian and English, punctuation dropped."""
    return re.findall(r"[0-9a-z']+|[^\W\d_a-z]+", normalize(text), flags=re.UNICODE)


def stem(token: str) -> str:
    """A deliberately small English stemmer.

    The corpus is short titles and labels, so a full Porter stemmer would over-
    merge ('learning' and 'learn' are the same here, 'lesson' is not). The
    three suffixes below are the ones learners actually type differently from
    the labels they are trying to reach.
    """
    if len(token) <= 3 or not EN_SCRIPT.search(token):
        return token
    for suffix, swap in (("ies", "y"), ("ing", ""), ("ed", ""), ("es", ""),
                         ("s", "")):
        if token.endswith(suffix) and len(token) - len(suffix) >= 3:
            candidate = token[: len(token) - len(suffix)] + swap
            if suffix == "s" and (token.endswith("ss") or token.endswith("us")):
                return token
            if suffix == "ing" and len(candidate) > 3 and candidate[-1] == candidate[-2]:
                candidate = candidate[:-1]
            if sum(ch in VOWELS for ch in candidate) == 0:
                return token
            return candidate
    return token


def terms(text: str, stop=EN_STOP | FA_STOP) -> list[str]:
    """Index terms: normalized, stopword-filtered, stemmed, de-duplicated."""
    out, seen = [], set()
    for token in raw_tokens(text):
        if token in stop or len(token) == 1:
            continue
        token = stem(token)
        if token in seen or token in stop:
            continue
        seen.add(token)
        out.append(token)
    return out


def fa_gloss_match(a: str, b: str) -> bool:
    """Do two Persian renderings name the same meaning?

    The taught gloss is one string ("شلوغ، سرش شلوغ") while a dictionary sense
    carries one meaning, so both sides are split on the separators the data
    uses and compared piece by piece. A one-letter piece is ignored: it would
    match almost every gloss in the base.
    """
    def pieces(value: str) -> list[str]:
        folded = fold_fa(value or "")
        return [part.strip() for part in re.split(r"[،,;/]| - ", folded)
                if part.strip()]

    for left in pieces(a):
        for right in pieces(b):
            if left == right:
                return True
            if min(len(left), len(right)) >= 3 and (left in right or right in left):
                return True
    return False


def char_ngrams(token: str, n: int = 4) -> list[str]:
    """Character n-grams for one term: what absorbs a typo or a suffix."""
    padded = f"#{token}#"
    if len(padded) <= n:
        return [padded]
    return [padded[i:i + n] for i in range(len(padded) - n + 1)]


def similarity(a: str, b: str) -> float:
    """0..100, the way RapidFuzz's ratio scores, so the 85 gate means the same."""
    a, b = normalize(a), normalize(b)
    if not a or not b:
        return 0.0
    if a == b:
        return 100.0
    return round(SequenceMatcher(None, a, b).ratio() * 100, 2)


def token_set_similarity(a: str, b: str) -> float:
    """Order-free overlap, so 'simple present lesson' meets 'Simple Present'.

    Jaccard rather than containment: containing the query's terms is not the
    same as being the query. "grammar" is contained in "There is / There are
    grammar" once the stopwords are gone, and containment scored that 100 -
    which handed a bare "grammar" question to whichever lesson happened to be
    listed first.
    """
    ta, tb = set(terms(a)), set(terms(b))
    if not ta or not tb:
        return similarity(a, b)
    overlap = len(ta & tb)
    union = len(ta | tb)
    return round(100 * overlap / union, 2)


def edit_distance(a: str, b: str) -> int:
    """Levenshtein, iterative and bounded in memory by the shorter string."""
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1,
                               previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def clip(text: str, width: int = 240) -> str:
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    return text if len(text) <= width else text[: width - 1].rstrip() + "…"
