"""Channel adapters over one contract reply.

Three channels, one shape:

    markdown  the web widget's default
    text      a terminal or a chat line: no ** markers, no markdown links
    json      an API response: the contract verbatim, plus the trace optionally

Citations and confidence are shown because the brief requires them, and they
are honest for a retrieval system: the learner can see which lesson answered
and how sure the lookup was.
"""

import json

from ..contract import Reply


def citation_line(reply: Reply, *, show_confidence: bool = True) -> str:
    if not reply.source_chunk_ids:
        return ""
    parts = [f"source: {', '.join(reply.source_chunk_ids)}"]
    if show_confidence:
        parts.append(f"confidence: {reply.confidence:.2f}")
    return " · ".join(parts)


def markdown(reply: Reply, *, show_confidence: bool = True) -> str:
    body = reply.answer.strip()
    cite = citation_line(reply, show_confidence=show_confidence)
    return f"{body}\n\n_{cite}_" if cite else body


def text(reply: Reply, *, show_confidence: bool = True) -> str:
    body = reply.answer.replace("**", "").strip()
    cite = citation_line(reply, show_confidence=show_confidence)
    return f"{body}\n\n{cite}" if cite else body


def json_response(reply: Reply, *, debug: bool = False) -> str:
    payload = reply.to_debug() if debug else reply.to_dict()
    return json.dumps(payload, ensure_ascii=False, indent=2)


CHANNELS = {"markdown": markdown, "text": text, "json": json_response}


def render(reply: Reply, channel: str = "markdown", **options) -> str:
    if channel not in CHANNELS:
        raise ValueError(f"unknown channel {channel!r}; choose from {sorted(CHANNELS)}")
    return CHANNELS[channel](reply, **options)
