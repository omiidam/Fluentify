"""kbchat - Fluentify's local, knowledge-base-only chatbot (no LLM).

Nothing in this package generates language. Every answer is either a written
canonical Q/A row, a structured lexicon record, or a chunk of the app's own
content rendered through a template. There is no API call, no sampling and no
model download: the knowledge base is a SQLite file that ships with the app.

    from kbchat import Assistant
    bot = Assistant.load()
    print(bot.ask("what does busy mean"))

Rebuild the knowledge base from the app's data files with:

    python3 -m kbchat.ingest            # writes kbchat/out/fluentify_kb.sqlite3
    python3 -m kbchat.eval.run_eval     # metrics over the golden set
"""

from pathlib import Path

from .contract import Reply, validate
from .model.store import open_store
from .model.templates import Templates
from .controller.router import Router

__all__ = ["Assistant", "Reply", "build", "kb_counts"]

KB_PATH = Path(__file__).resolve().parent / "out" / "fluentify_kb.sqlite3"
DEFAULT_GATE = 0.55


class Assistant:
    """The public facade: one object, one `ask()`."""

    def __init__(self, store, *, encoder: str = "hashing", gate: float = DEFAULT_GATE):
        self.store = store
        self.gate = gate
        self.router = Router(store, encoder=encoder, gate=gate,
                             templates=Templates.load())

    @classmethod
    def load(cls, kb_path: str | Path | None = None, *, encoder: str = "hashing",
             gate: float = DEFAULT_GATE, rebuild: bool = False) -> "Assistant":
        path = Path(kb_path) if kb_path else KB_PATH
        if rebuild or not path.exists() or path.stat().st_size == 0:
            from .ingest import build as build_kb  # local: keeps import cost off load
            build_kb(path, encoder_name=encoder)
        return cls(open_store(path), encoder=encoder, gate=gate)

    def ask(self, message: str, *, session_id: str = "local",
            module: str | None = None, tags: tuple[str, ...] = ()) -> Reply:
        return self.router.answer(message, session_id=session_id, module=module,
                                  tags=tags)

    def answer(self, message: str, **kwargs) -> dict:
        """The contract dict, validated - what the API channel returns."""
        payload = self.ask(message, **kwargs).to_dict()
        validate(payload)
        return payload

    def stats(self) -> dict:
        return {**self.store.counts(), **self.router.retriever.stats(),
                "encoder": self.router.encoder_name}


def build(kb_path: str | Path | None = None, *, encoder: str = "hashing") -> dict:
    """Build the knowledge base from the app's data files and report counts."""
    from .ingest import build as build_kb
    return build_kb(Path(kb_path) if kb_path else KB_PATH, encoder_name=encoder)


def kb_counts(kb_path: str | Path | None = None) -> dict:
    path = Path(kb_path) if kb_path else KB_PATH
    return open_store(path).counts()
