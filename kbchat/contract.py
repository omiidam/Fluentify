"""The response contract every layer has to satisfy.

The contract is the boundary between the Controller and the View: the
Controller fills it, the View renders it, and nothing else may add a field to
the answer. Keeping the shape in one place is what makes the fallback path and
the retrieval path indistinguishable to callers - a caller never has to ask
whether an answer was retrieved, because `source_chunk_ids` is empty exactly
when it was not.
"""

from dataclasses import dataclass, field

CONTRACT_KEYS = ("answer", "source_chunk_ids", "confidence", "intent",
                 "next_actions", "fallback_used")

MIN_CONFIDENCE = 0.55
MAX_ALTERNATIVES = 3


@dataclass
class Reply:
    """One answer, with the evidence that produced it."""

    answer: str = ""
    source_chunk_ids: list[str] = field(default_factory=list)
    confidence: float = 0.0
    intent: str = "unknown"
    next_actions: list[str] = field(default_factory=list)
    fallback_used: bool = False
    # Not part of the contract: what the pipeline used to get here, kept for
    # logging, the evaluation harness and the CLI's debug line.
    faq_id: str | None = None
    route: str = "fallback"
    lang: str = "en"
    normalized: str = ""
    latency_ms: float = 0.0
    alternatives: list[dict] = field(default_factory=list)
    # Every candidate the retriever returned, best first: what recall@5 is
    # measured against, without showing all of it to the learner.
    retrieved: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Exactly the six contract keys, nothing else."""
        return {
            "answer": self.answer,
            "source_chunk_ids": list(self.source_chunk_ids),
            "confidence": round(float(self.confidence), 4),
            "intent": self.intent,
            "next_actions": list(self.next_actions),
            "fallback_used": bool(self.fallback_used),
        }

    def to_debug(self) -> dict:
        """The contract plus the trace, for logs and the evaluation report."""
        out = self.to_dict()
        out.update({
            "faq_id": self.faq_id,
            "route": self.route,
            "lang": self.lang,
            "normalized": self.normalized,
            "latency_ms": round(self.latency_ms, 3),
            "alternatives": list(self.alternatives),
            "retrieved": list(self.retrieved),
        })
        return out


def validate(payload: dict) -> None:
    """Raise if a reply would break the contract. Used by the checks."""
    missing = [k for k in CONTRACT_KEYS if k not in payload]
    if missing:
        raise ValueError(f"reply is missing contract keys: {missing}")
    if not isinstance(payload["answer"], str) or not payload["answer"].strip():
        raise ValueError("reply has an empty answer")
    if not isinstance(payload["source_chunk_ids"], list):
        raise ValueError("source_chunk_ids must be a list")
    conf = payload["confidence"]
    if not isinstance(conf, (int, float)) or not 0.0 <= conf <= 1.0:
        raise ValueError("confidence must be a number in 0..1")
    if not isinstance(payload["fallback_used"], bool):
        raise ValueError("fallback_used must be a bool")
    # A retrieved answer must cite something; a fallback must not pretend to.
    if payload["fallback_used"] and payload["source_chunk_ids"]:
        raise ValueError("a fallback answer cannot cite a chunk")
    if not payload["fallback_used"]:
        cites = list(payload["source_chunk_ids"])
        # Conversational replies are template-voiced, not retrieved; they are
        # the one family allowed to stand without a citation.
        if not cites and payload.get("intent") not in CITATION_FREE:
            raise ValueError("a non-fallback answer needs a citation")


CITATION_FREE = {"smalltalk", "greeting", "thanks", "goodbye", "help"}
