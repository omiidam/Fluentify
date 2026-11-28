"""BM25 over the indexed chunks - the lexical half of the hybrid retrieval.

`rank_bm25`'s BM25Okapi is the library named in the brief; this is the same
formula in 40 lines, because the corpus here is a few hundred chunks and the
package is not installed in an offline build. Scores are comparable across
queries only after normalisation, which the retriever does.
"""

import math
from collections import Counter

K1 = 1.5
B = 0.75


class BM25:
    def __init__(self, docs: list[list[str]]):
        self.docs = docs
        self.n = len(docs)
        self.lengths = [len(d) for d in docs]
        self.avg = (sum(self.lengths) / self.n) if self.n else 0.0
        self.freqs = [Counter(d) for d in docs]
        df: Counter = Counter()
        for doc in freqs_unique(docs):
            df.update(doc)
        self.idf = {
            term: math.log(1 + (self.n - count + 0.5) / (count + 0.5))
            for term, count in df.items()
        }

    def scores(self, query_terms: list[str]) -> list[float]:
        """One score per document, in this index's order."""
        out = [0.0] * self.n
        if not self.n or not query_terms:
            return out
        for i, freq in enumerate(self.freqs):
            length = self.lengths[i] or 1
            total = 0.0
            for term in query_terms:
                tf = freq.get(term, 0)
                if not tf:
                    continue
                idf = self.idf.get(term, 0.0)
                total += idf * (tf * (K1 + 1)) / (
                    tf + K1 * (1 - B + B * length / (self.avg or 1)))
            out[i] = total
        return out

    def top(self, query_terms: list[str], k: int = 15) -> list[tuple[int, float]]:
        scored = list(enumerate(self.scores(query_terms)))
        scored.sort(key=lambda pair: (-pair[1], pair[0]))
        return [pair for pair in scored[:k] if pair[1] > 0]


def freqs_unique(docs: list[list[str]]) -> list[set[str]]:
    """Each document's distinct terms, for document frequency."""
    return [set(doc) for doc in docs]
