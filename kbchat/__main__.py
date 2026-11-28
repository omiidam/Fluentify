#!/usr/bin/env python3
"""A terminal channel for the chatbot - the View's third adapter.

    python3 -m kbchat                 # interactive
    python3 -m kbchat "define busy"   # one question, rendered, exit
    python3 -m kbchat --json "define busy"
    python3 -m kbchat --debug "busy"  # show route, confidence and candidates

It shows the same contract the web channel would: the answer, its citation and
its confidence, and nothing the knowledge base did not supply.
"""

import argparse
import sys

from . import Assistant
from .view.render import render


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("message", nargs="*", help="one question; omit for a REPL")
    parser.add_argument("--channel", default="markdown",
                        choices=["markdown", "text", "json"])
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--session", default="cli")
    parser.add_argument("--kb", default=None)
    args = parser.parse_args()

    assistant = Assistant.load(args.kb)
    channel = "json" if args.debug else args.channel

    def ask(message: str) -> None:
        reply = assistant.ask(message, session_id=args.session)
        if args.debug:
            print(render(reply, "json", debug=True))
        else:
            print(render(reply, channel))
        print()

    if args.message:
        ask(" ".join(args.message))
        return 0

    stats = assistant.stats()
    print(f"Fluentify knowledge base — {stats['chunk']} sections, "
          f"{stats['qa']} written questions, {stats['lexicon']} words. "
          f"No model: every answer is retrieved. Ctrl-D to leave.")
    print()
    while True:
        try:
            message = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not message:
            continue
        if message.lower() in {"exit", "quit", "bye"}:
            return 0
        ask(message)


if __name__ == "__main__":
    sys.exit(main())
