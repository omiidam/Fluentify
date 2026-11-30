#!/usr/bin/env python3
"""Run every check, in the order that makes a failure easiest to read.

    python3 tools/check_all.py

Every suite answers a different question:

  harness        can the bot answer what a learner asks? (capability)
  harness_round5 is the content well-formed and the input handling safe?
  tests_js_vs_python  does the APK engine still agree with the CLI, message
                      for message?
  tests_flow_parity   do they still agree over a *conversation*? Memory only
                      shows up across several messages, so a single-message
                      test cannot see it at all.
  harness_stt   is the CEFR listening grader still calibrated, is stt.json still
                the shape the web app, the CLI and Android all read, and does
                the offline bundle still start?
  check_manifest  is every android: attribute in the manifest one the platform
                actually defines? There is no SDK here, so this is the only
                thing standing between a typo and a CI round trip.
  check_kotlin   does the Kotlin avoid the constructs that have actually
                failed a build here? Narrow and named, not a type checker -
                Gradle in CI is still the real gate.
  check_ui      is the page wired up - does every generated panel repaint when
                it opens, does the mic repaint on save, is toast() defined?
                Static, because the only real test is a browser and this
                project has no browser automation. It catches the Review panel
                opening blank, which looked like data loss and was not.
  check_listen  is Adult Listen conversation-first and honest? Every card is a
                daily.json record joined by id, the topics are the
                phrases.json order filtered to real conversations, playback is
                the device voice with no invented timestamps, and the BBC
                catalog is byte-identical to its preservation manifest.
  check_pronunciation  is the Sounds panel a course rather than a chart? Every
                lesson has the nine template parts, one contrast, and sounds
                that exist; the placement keys are in range; the page has the
                stage, module, hooks and route; the APK bundle carries the data.
  check_spell   is the composer's spelling layer complete, offline, and wired
                to the field? The dictionary is the file build_spell.py
                compiles, the checker is one local script, the rules include
                the meat/meet sentence no dictionary can see, nothing is
                replaced while typing, and the APK carries both files.
  check_boot    do the loading screen's bar and its percentage agree? The
                label is the readout people actually read, and it used to run
                ahead of the bar it was reporting. Runs the shipped Boot code
                against a two-element stub, and refuses a CSS transition on
                the bar, because that is what put the two on separate clocks.
  check_path    is there a learning path? Seven CEFR level spaces, one written
                course, and a final examination whose six skills are each
                marked by something that can actually mark them. Refuses a
                second course while its curriculum is unwritten, a level with
                no space, a lesson with nothing in it, and - the one that
                matters - an exam result that reports speaking as passed when
                no speech was ever heard.
  check_bidi    does a line carrying both languages keep every character,
                each script in its own direction? It runs the shipped
                renderer, because a dropped parenthesis is invisible in a
                screenshot and this shipped once.
  check_seed_clock  is the fifty-message gate's clock right? It runs the
                shipped Seed code against a pinned clock at every hour of a
                day and both sides of midnight in Tehran (20:30 UTC), and
                refuses a countdown that is written once and then freezes, or
                a session that needs a reload to unlock.
  check_weekly  does the weekly quiz open on Friday morning Tehran time and ask
                the Friday-to-Thursday week that just closed, the same paper for
                the same week and a score that needs answers
  check_mastery does anything come back, and on time? The spaced-repetition
                ledger over the daily ticks, the weekly quiz and Review
  check_errors  does a mistake the app diagnosed ever add up? One log fed by the
                level check, the quiz and the drills, and a profile that says so
  check_practice are the four new drills sound? Word partners, register, the ear
                test over the phonetics pairs, and the word-level comparison
                behind dictation and speaking
  check_daily   is the Daily English catalog sound, and do the CLI, the APK
                engine and the page pick the same three items for the same
                local date? The rotation exists in three places, one per
                runtime, and this compares all three over a year of dates and
                five timezones - including both 2026 daylight-saving nights,
                where the wait to midnight is not 24 hours.
  check_lexicon   is the dictionary sound, does it answer through the chat, and
                is it still invisible? No route, no panel, no tab: it is
                knowledge behind the existing conversation, and this refuses
                both a malformed shard and a new dictionary surface.
  check_slang     is the slang and idiom bank sound, bilingual and reachable?
                Four sources are assembled into one file; every way that can go
                wrong ships silently, so the counts, the Persian coverage, the
                filtering and the two engines that read it are all checked.
  check_kids     is the kids experience real, and is it invisible to adults?
                Ages 0-14 get their own home, word bank, mini lessons, stories,
                reading, listening, phrases and a kid-safe chat; 15 and over
                get the app exactly as it was. Refuses a quiz whose answer is
                not one of its own options, a word with no Persian, a band
                boundary other than 15, and any kids selector that is not
                behind body.kids.
  check_books     is the library sound, and is the Books panel wired to it?
                Every word needs a Persian meaning, an English definition and
                examples that actually use the word; the tile, the panel, the
                route and the APK's own copy of the file must all be present,
                because each one alone leaves a button that does nothing.
  check_reading  are the six reading strategies teachable and wired? Each
                one explains itself in both languages, carries a passage its
                own questions are answered from, and holds blanks, choice,
                true/false and a writing task with a model answer. A blank
                whose answer is not in its passage, or a choice key that sits
                on B every time, teaches the wrong thing silently.
  check_analyser  is the bundled grammar engine accurate and honest? It runs
                the shipped 3.5 MB bundle over the sentences the feature was
                specified against plus contractions, unpunctuated input,
                unknown names, a garden-path sentence and mixed script, and
                refuses any dependency label, any invented offset, and any
                lesson chip whose topic the Knowledge Base cannot answer.
  check_informal  is the 280-pair informal sentence bank complete and
                reachable? Every pair has both halves, no sentence is stored
                twice, and typing a stored sentence answers with its
                translation instead of the generic menu.
  check_web_dict  is the free-dictionary fallback honest and cheap? It only
                asks about one real word, remembers a 404 but not a timeout,
                says where the senses came from instead of inventing a
                Persian gloss, and the two formatters produce one string.

Exit code is non-zero if any suite fails.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SUITES = [
    ("content & input integrity", [sys.executable, "tools/harness_round5.py"]),
    ("capability harness", [sys.executable, "tools/harness.py"]),
    ("python/js message parity", [sys.executable, "tests_js_vs_python.py"]),
    ("python/js conversation parity", [sys.executable, "tests_flow_parity.py"]),
    ("BBC grader & speech-to-text", [sys.executable, "tools/harness_stt.py"]),
    ("android manifest", [sys.executable, "tools/check_manifest.py"]),
    ("page wiring (static)", [sys.executable, "tools/check_ui.py"]),
    ("adult listen catalog", [sys.executable, "tools/check_listen.py"]),
    ("pronunciation studio", [sys.executable, "tools/check_pronunciation.py"]),
    ("composer spell check", [sys.executable, "tools/check_spell.py"]),
    ("boot loading meter", [sys.executable, "tools/check_boot.py"]),
    ("level check", [sys.executable, "tools/check_level.py"]),
    ("learning path", [sys.executable, "tools/check_path.py"]),
    ("account + certificate", [sys.executable, "tools/check_auth.py"]),
    ("mixed english/persian lines", [sys.executable, "tools/check_bidi.py"]),
    ("daily seed clock", [sys.executable, "tools/check_seed_clock.py"]),
    ("daily english rotation", [sys.executable, "tools/check_daily.py"]),
    ("weekly quiz", [sys.executable, "tools/check_weekly.py"]),
    ("mastery schedule", [sys.executable, "tools/check_mastery.py"]),
    ("error log & profile", [sys.executable, "tools/check_errors.py"]),
    ("practice drills", [sys.executable, "tools/check_practice.py"]),
    ("offline grammar analyser", [sys.executable, "tools/check_analyser.py"]),
    ("dictionary knowledge", [sys.executable, "tools/check_lexicon.py"]),
    ("vocabulary senses", [sys.executable, "tools/check_senses.py"]),
    ("chat knowledge", [sys.executable, "tools/check_chat_knowledge.py"]),
    ("starter chips", [sys.executable, "tools/check_starters.py"]),
    ("web dictionary fallback", [sys.executable, "tools/check_web_dict.py"]),
    ("vocabulary domains", [sys.executable, "tools/check_vocab.py"]),
    ("vocabulary examples", [sys.executable, "tools/check_vocab_examples.py"]),
    # The knowledge base behind the word page, and the mastery ladder the
    # vocabulary home reads: one checks the content, the other the evidence.
    ("vocabulary knowledge base", [sys.executable, "tools/check_vocab_use.py"]),
    ("vocabulary mastery", [sys.executable, "tools/check_vocab_progress.py"]),
    ("vocabulary discover", [sys.executable, "tools/check_vocab_dialogues.py"]),
    ("knowledge-base chatbot", [sys.executable, "tools/check_kbchat.py"]),
    ("kids experience", [sys.executable, "tools/check_kids.py"]),
    ("kids content audit", [sys.executable, "tools/audit_kids_content.py"]),
    ("kids colour contrast", [sys.executable, "tools/check_kids_contrast.py"]),
    ("hero quest", [sys.executable, "tools/check_quest.py"]),
    ("word quest", [sys.executable, "tools/check_wordquest.py"]),
    ("hero quest learning", [sys.executable, "tools/check_quest_learning.py"]),
    ("books & library panel", [sys.executable, "tools/check_books.py"]),
    ("reading strategies panel", [sys.executable, "tools/check_reading.py"]),
    ("reading loop", [sys.executable, "tools/check_reading_loop.py"]),
    ("mini stories panel", [sys.executable, "tools/check_stories.py"]),
    ("slang & idiom bank", [sys.executable, "tools/check_slang.py"]),
    ("informal sentence bank", [sys.executable, "tools/check_informal.py"]),
    ("journey framework", [sys.executable, "tools/check_journeys.py"]),
    ("android kotlin (static)", [sys.executable, "tools/check_kotlin.py"]),
]


def main() -> int:
    results = []
    for label, cmd in SUITES:
        proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        tail = [line for line in proc.stdout.strip().split("\n") if line.strip()]
        summary = tail[-1] if tail else "(no output)"
        # A failing suite states its reasons on stdout, and its last line is
        # only the count: "FAIL 1 problem(s) in the kids experience". Without
        # the lines above it the CI log says a suite failed and never says
        # which check did, which is how a run gets diagnosed from memory. Keep
        # the reasons, not just the tally.
        reasons = [line.strip() for line in tail if line.lstrip().startswith("FAIL")]
        results.append((label, proc.returncode, summary, proc.stderr, reasons))

    width = max(len(label) for label, _, _, _, _ in results)
    print()
    failed = 0
    for label, code, summary, stderr, reasons in results:
        mark = "PASS" if code == 0 else "FAIL"
        failed += code != 0
        print(f"  {mark}  {label.ljust(width)}   {summary}")
        if code != 0:
            for line in (reasons or [])[:8]:
                print(f"        {line}")
            for line in stderr.strip().split("\n")[-5:]:
                print(f"        {line}")
    print()
    if failed:
        print(f"{failed} of {len(results)} suites failed")
        return 1
    print(f"all {len(results)} suites green")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
