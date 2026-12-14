#!/usr/bin/env python3
"""Source-level checks for the parts of the UI that only exist in the page.

The other suites cover Python: content, the bot engine, the BBC grader, the
manifest. None of them can see a panel that opens empty, because that is a
rendering bug and nothing in Python renders.

The bug this file exists for: the Review panel opened completely blank. The
words were saved, the badge counted them, localStorage had them - and
togglePanel only flipped a CSS class, so nothing on that path ever called
Review.paint(). It is invisible when you read the code, because every piece of
it is correct in isolation.

These are static checks, not a DOM test. Running the real page needs a
browser, and this project deliberately has no browser-automation dependency;
the interactive equivalent is done in the browser during development. What is
asserted here is that the wiring exists at all, which is what regressed.

    python3 tools/check_ui.py
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "webapp.py"
BOOT = ROOT / "web" / "boot" / "boot.js"
BOOT_CSS_FILE = ROOT / "web" / "boot" / "boot.css"
BOOT_HTML_FILE = ROOT / "web" / "boot" / "boot.html"
BUILT = ROOT / "android/app/src/main/assets/www/index.html"

FAILURES: list[str] = []
CHECKS = 0


def check(name: str, ok: bool, detail: str = "") -> None:
    global CHECKS
    CHECKS += 1
    if not ok:
        FAILURES.append(f"{name}{': ' + detail if detail else ''}")


def fn_body(src: str, name: str) -> str:
    """The body of `name(...)` up to its closing brace at the same indent."""
    # A TypeScript return type may sit between ')' and '{' (gateUp(): boolean {).
    m = re.search(rf"(?:function\s+)?\b{re.escape(name)}\s*\([^)]*\)\s*(?::\s*[^{{]*)?\{{", src)
    if not m:
        return ""
    start = m.end()
    depth, i = 1, start
    while i < len(src) and depth:
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
        i += 1
    return src[start:i - 1]


def obj_method(src: str, obj: str, method: str) -> str:
    m = re.search(rf"\b{re.escape(obj)}\s*=\s*\{{", src)
    if not m:
        return ""
    # methods live inside the object literal; scan forward for the name
    start = m.end()
    depth, i = 1, start
    while i < len(src) and depth:
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
        i += 1
    block = src[start:i - 1]
    m2 = re.search(rf"(?:^|\n)\s*{re.escape(method)}\s*\([^)]*\)\s*\{{", block)
    if not m2:
        return ""
    d, j = 1, m2.end()
    while j < len(block) and d:
        if block[j] == "{":
            d += 1
        elif block[j] == "}":
            d -= 1
        j += 1
    return block[m2.end():j - 1]


def main() -> int:
    if not SRC.exists():
        print(f"FAIL  {SRC} missing")
        return 1
    src = SRC.read_text(encoding="utf-8")
    # The Vocabulary panel is TypeScript: its pages are components under
    # web/app/src/vocab, so the checks below read them rather than the page.
    VOCAB = ROOT / "web" / "app" / "src" / "vocab"
    vocab_discover = (VOCAB / "Discover.tsx").read_text(encoding="utf-8")
    vocab_reader = (VOCAB / "Reader.tsx").read_text(encoding="utf-8")
    vocab_store = (VOCAB / "store.ts").read_text(encoding="utf-8")
    vocab_ports = (VOCAB / "ports.ts").read_text(encoding="utf-8")
    # Grammar is TypeScript too: its lesson, its drill, its schedule and its
    # dashboard are components and a store under web/app/src/grammar, so the
    # checks in the grammar section below read those, not the page - the same
    # split Vocabulary has had since its own move.
    GRAMMAR = ROOT / "web" / "app" / "src" / "grammar"
    grammar_panel = (GRAMMAR / "GrammarPanel.tsx").read_text(encoding="utf-8")
    grammar_store = (GRAMMAR / "store.ts").read_text(encoding="utf-8")
    grammar_search = (GRAMMAR / "search.tsx").read_text(encoding="utf-8")
    grammar_mount = (GRAMMAR / "mount.tsx").read_text(encoding="utf-8")
    # Reading is TypeScript too: its strategies, stories, books and paging
    # frame are modules under web/app/src/reading, and the pager checks
    # below read Book.ts rather than the page - the same split the
    # vocabulary and grammar moves made.
    READING = ROOT / "web" / "app" / "src" / "reading"
    reading_book = (READING / "Book.ts").read_text(encoding="utf-8")
    # The boot screen is authored in TypeScript (web/boot/boot.ts) and built to
    # this file, which both the page and the APK inline as it is shipped. The
    # boot-specific checks read it here for the same reason they used to read
    # webapp.py: the string in the template was the module, and now this is.
    loader = BOOT.read_text(encoding="utf-8") if BOOT.exists() else ""
    boot_css = BOOT_CSS_FILE.read_text(encoding="utf-8") if BOOT_CSS_FILE.exists() else ""
    boot_html = BOOT_HTML_FILE.read_text(encoding="utf-8") if BOOT_HTML_FILE.exists() else ""
    boot_src = "\n".join([src, loader, boot_css, boot_html])

    # ------------------------------------------------- WCAG 2.5.3 label in name --
    # Lighthouse caught three tiles whose visible text was not inside the
        # A voice-control user says what they can see, so those tiles could not be
    # activated by their own label. The score was still 1.0, which is exactly
    # why it needed a check rather than a number to watch.
    for m in re.finditer(
        r'<button[^>]*class="hbtn[^"]*"[^>]*aria-label="([^"]+)"[^>]*>\s*'
        r'<i>[^<]*</i>\s*<span>([^<]+)</span>', src,
    ):
        name, visible = m.group(1), m.group(2).strip()
        check(f"the {visible!r} tile is named after what it says",
              visible.lower() in name.lower(),
              f'aria-label={name!r} does not contain the visible text; '
              f"a voice-control user cannot say {visible!r} to open it")

    # ---------------------------------------------------- lazy word archive --
    # word_arch.json is 302 KB of boot payload and only fills the Sentences
    # panel's word chips, so it is fetched on first use.
    # The boot statements are the top-level calls after PANEL_ON_OPEN is
    # declared; the hook that does fetch word_arch lives above them, so the
    # window has to start after it or this check just finds its own fix.
    boot = src[src.rindex("PANEL_ON_OPEN"):]
    boot = boot[boot.index("};") + 2:]
# ---------------------------------------------------------------- sections --
    # This used to be deferred on purpose: 450 KB of word chips that nobody
    # sees until the Sentences panel opens, so fetching them at boot looked
    # like waste. With the loading screen held for five seconds, deferring
    # saves nothing the user is waiting on and leaves that panel feeling
    # broken on first open. The word index is read during boot now; the
    # open-panel hook below stays as the fallback for a read that failed.
    #
    # The list inside loadAllSections is the boot's entire value. A section
    # dropped from it goes back to loading on first tap, and nothing else
    # would say so - the app would still open, just slower to be usable.
    boot_sections = re.search(r"async function loadAllSections\(\)\s*\{([\s\S]*?)\n\}", src)
    boot_body = boot_sections.group(1) if boot_sections else ""
    for fn, why in (("window.loadGrammar", "Grammar"),
                    ("loadPhrases", "Sentences"),
                    ("loadListening", "Listening"),
                    ("loadWordArch", "the word index behind the chips"),
                    ("bbcDoc", "the audio catalog")):
        check(f"{why} is read during boot",
              boot_sections is not None and fn in boot_body,
              f"{fn} is missing from loadAllSections(), so that section is "
              "back to loading on first tap")
    # Vocabulary is TypeScript now: it reads its domains when its own panel
    # mounts, from one store, and every page is a view over that store.
    check("Vocabulary reads its domains when the panel mounts",
          "book.mount();" in (ROOT / "web" / "app" / "src" / "vocab" / "mount.tsx")
          .read_text(encoding="utf-8")
          and "json<{ fa?: string; items?: Domain[] }[]>('vocabulary')" in vocab_store,
          "a panel that fetches its own domain list on first paint is a panel "
          "that opens on nothing")
    check("the boot reports progress rather than spinning blindly",
          "Boot.step(" in boot_body and "Boot.step(0," in boot_body,
          "a bar that never moves is worse than the bouncing tile, because "
          "it looks like a stall")
    check("one unreadable section does not abandon the rest of the boot",
          re.search(r"try \{ await run\(\); \} catch", boot_body) is not None,
          "Promise.all rejects on the first failure, so one missing file "
          "leaves every later section unbuilt")

    # The loading card used to end by focusing the chat field, and the first
    # paint did it again. On a phone that is a request for the soft keyboard:
    # it slid up over the loading screen at 100% every time a room switch
    # reloaded the page, and stayed there. The field is focused only where a
    # mouse is pointing and no touch is present, which is the case a keyboard
    # helps; a phone opens it when the learner taps.
    check("the composer has one focus policy instead of scattered focus calls",
          "function composerFocus()" in src, "composer focus is ad hoc again")
    # The hide path is in the compiled loader now, and the compiler drops the
    # comments, so the anchor is the code: the composer is reached through its
    # one focus policy and never by a bare focus() call.
    hide_body = ""
    if "composerFocus()" in loader:
        at = loader.index("composerFocus()")
        hide_body = loader[max(0, at - 600):at + 200]
    check("the loading screen does not raise the on-screen keyboard",
          "composerFocus()" in hide_body and "input.focus(" not in hide_body,
          "hiding the boot card focuses the composer, so Android opens a "
          "Persian keyboard over the first screen")
    # The card used to carry an entrance animation: a fade-in first, then a
    # .72s rise-and-settle. Both were measured on the phone and both cost the
    # first frame the card's contents - a transform animation promotes it to
    # its own compositor layer, and on a cold renderer that layer arrived a
    # frame after the backdrop, so the screen was an empty rounded rect, then
    # a card whose bar already read 100%. The card is the first thing anyone
    # sees; it is painted in one piece or not at all.
    card_rule = re.search(r"\n  \.boot-in \{([^}]*)\}", boot_css)
    # the property, not the word: the rule's own comment explains why it has
    # none, and a substring test would read that explanation as a declaration
    check("the loading card has no entrance animation",
          card_rule is not None
          and re.search(r"(^|[;{]\s*)animation\s*:", card_rule.group(1)) is None,
          "an animation on .boot-in promotes the card to its own layer, so a "
          "cold start paints its empty shell before its contents")
    # The first raster has to be the boot screen itself: an opaque card on an
    # opaque field, and none of the card's two most expensive paints, neither
    # of which is visible during the seconds it runs.
    check("the boot backdrop paints an opaque colour before its gradients",
          re.search(r"\n  \.boot \{[^}]*background-color: var\(--surf-3\)", boot_css) is not None
          and re.search(r"\n  \.boot \{[^}]*background-image:\s+radial-gradient", boot_css) is not None,
          "a background of gradients alone is transparent until it rasterises, "
          "so a cold start shows the page behind the boot screen")
    check("the loading card paints an opaque colour before its gradient",
          card_rule is not None
          and "background-color:" in card_rule.group(1)
          and "background-image: linear-gradient" in card_rule.group(1),
          "the card is a gradient and nothing else, so its first frame shows "
          "the backdrop through the rounded rect")
    check("the card's sweep and shadow wait for the first paint",
          re.search(r"\.boot-in::after \{ content: none; \}", boot_css) is not None
          and re.search(r"html\.boot-lit \.boot-in \{[^}]*box-shadow", boot_css) is not None
          and re.search(r"classList\.add\(['\"]boot-lit['\"]\)", boot_src) is not None,
          "a full-card animated gradient and a 90px blur are the two most "
          "expensive paints on the cold first frame, and neither is visible "
          "in the first seconds of the cycle")
    check("the boot fox decodes with the layout instead of after it",
          re.search(r'<img class="boot-fox"[^>]*fetchpriority="high"[^>]*decoding="sync"',
                    boot_html) is not None,
          "decoding=async leaves the well empty in the frame the card paints")
    tail = src[src.rindex("Seed.load();"):][:260]
    check("the first paint does not raise the on-screen keyboard",
          "composerFocus()" in tail and "input.focus(" not in tail,
          "the boot ends by focusing the composer")
    check("focus is only offered where a mouse can type",
          "navigator.maxTouchPoints" in src and "'(pointer: fine)'" in src,
          "without the touch and pointer checks the guard is decoration")

    hooks = re.search(r"PANEL_ON_OPEN\s*=\s*\{(.*?)\n\};", src, re.S)
    hook_body = hooks.group(1) if hooks else ""
    check("opening the Sentences panel is what fetches word_arch",
          "loadWordArch" in hook_body,
          "otherwise the word chips are a placeholder that never fills")
    # "save apple to review" looks a word up in the archive, so that path has
    # to wait for it rather than report the word as unknown.
    review = fn_body(src, "matchReviewCommand")
    check("saving a word waits for word_arch if it is not loaded",
          "await loadWordArch()" in review,
          "otherwise saving before the Sentences panel was ever opened fails")

    # The Sentences panel was a list of 39 sentence banks under A1..C2 headings,
    # each with a row of word-form chips and a second search of its own. That
    # was an older architecture beside the journeys, teaching a handful of
    # canned sentences per topic, and it is gone: the panel is five journey
    # cards and nothing else.
    phrases = fn_body(src, "loadPhrases")
    for jid in ("travel", "sports", "makeup", "food", "tech", "entertainment",
                "social", "nature", "fashion", "health", "home", "work", "money"):
        check(f"the Sentences panel offers the {jid} journey",
              f"Journey.card('{jid}', false)" in phrases)
    check("travel is drawn by the same card builder as every other journey",
          "Travel.card" not in src,
          "a second travel card is what made it the odd card in the list")
    check("the old sentence-bank list is gone from the Sentences panel",
          ".ftopic" not in phrases and "/api/phrases" not in phrases
          and "byLevel" not in phrases,
          "the A1..C2 bank headings and their word chips were the removed architecture")
    check("the chip painter went with the chips",
          "paintWordArch" not in src and "wd-chips" not in src,
          "a painter with no slots is dead code")
    # The panel does have a search now, but it filters the journey cards that
    # are actually on screen - not the removed sentence banks.
    check("the Sentences search filters the journey cards, not the removed banks",
          "attach('fpanel', '.jn-entry'" in src
          and "attach('fpanel', '.ftopic'" not in src,
          "a search box over nothing is a broken control")
    check("the Sentences heading no longer promises a CEFR ladder",
          "<h3>Everyday sentences — " in src
          and "<h3>Everyday sentences A1" not in src,
          "the heading names the panel and its Persian meaning, not a band range")

    # ------------------------------------------------------- failed sends --
    # Two bugs shared by both builds: a message that produced no reply still
    # cost one of the fifty daily ones, and the composer was already cleared so
    # the words were gone unless they were put back.
    send = fn_body(src, "send")
    check("a failed send refunds the daily message",
          "Seed.add(-1)" in send,
          "nothing was taught, so nothing should have been charged")
    check("a failed send puts the words back in the composer",
          "input.value = text" in send,
          "losing a typed Persian sentence to a dropped connection is not acceptable")

    # The offline build is a separate copy of this path, produced by
    # build_apk_ui.py. It regressed silently once because the two were matched
    # as exact strings and any edit to one broke the other's pattern.
    builder = (ROOT / "build_apk_ui.py").read_text(encoding="utf-8")
    check("the offline build gets the same failure handling",
          builder.count("Seed.add(-1)") >= 1 and builder.count("input.value = text") >= 1,
          "build_apk_ui.py rewrites send(); it must keep both repairs")

    # ---------------------------------------------------------- bbc list --
    # The header used to carry a caption: how many episodes are listed, how
    # many were dropped and where the audio comes from. The level tabs already
    # say what the list holds, so the caption was removed and the header is the
    # back button alone.
    bbc = fn_body(src, "loadBBC")
    check("loadBBC exists", bool(bbc))
    check("the bbc header carries no caption paragraph",
          "bbc-note" not in src and "note.textContent" not in bbc,
          "the removed caption must not come back over the list")
    # BBC's transcript PDFs are not dependable from the WebView, so the list
    # must not offer a control that opens one. The grade still comes from the
    # transcript; only its dead download link is gone.
    check("free BBC cards carry a lock and no play control",
          "e.locked" in bbc and "lockbadge" in bbc and "Unlock with Premium" in bbc
          and "e.audio || e.locked" in bbc,
          "a free reader must see the lock on BBC, not a silent empty list")
    # One seal everywhere, and the brand word in Latin letters: the four lock
    # chips were drawn three different ways before, and two of them said
    # پریمیوم, which no newcomer reads as the product name.
    check("the listen panel takes the same banner as every other section",
          "lpanel: 'brand/listen/hero.jpg'" in src
          and "<h3>Listening — " in src
          and "Adult listening" not in src and "lc-stats" not in src
          and "lc-hero" not in src
          and "Listen to real conversations." not in src,
          "one banner builder for all sections: the title and its Persian "
          "meaning inside the section's own picture, nothing else")
    check("every lock chip is the one seal",
          ".lockbadge{" in src and ".lockbadge svg{" in src
          and "class=\"lockbadge\"" in src,
          "the seal must be styled in one place and used by every section")
    check("the seal says Premium, not a translation",
          "<span>Premium</span>" in src and "lc-lock" not in src
          and "bbc-lock" not in src,
          "Premium is the product name; the chip must not carry a Persian copy "
          "and the two unstyled lock classes must stay gone")
    # Listen locks: the first two talks in app order open for free; every
    # other talk card and whole-topic card carries the lock and the market.
    check("listen talk cards carry the lock for locked talks",
          "row.locked" in src and "lockBadge" in src and "paintTalk" in src
          and "openMarket" in src,
          "locked talks must show the lock, not a player that goes nowhere")
    # Every topic stays on the home grid, and a partly free topic keeps its
    # open talks while saying how many are open.
    check("every listen topic is listed, open or locked",
          "freeTalks" in src and "' of ' + t.talks.length + ' open free'" in src,
          "hiding a paid topic hides the size of the library")
    check("the low-token warning offers the market",
          "prem-open-low" in src and "left <= 2" in src and "+ Open market" in src,
          "at two tokens left the user needs the way out in front of them")
    check("the return line exists for free daily tokens",
          'id="prem-return"' in src and "prem-return" in src,
          "free users must be told when their tokens return")
    # Offline (APK) locks: the free gates must run in the offline boot, with
    # the same first-two rules as the server, and premium/kids must be able
    # to re-derive the full shelf. Vocab locking every domain shipped once
    # because the boot read a global nothing ever set; Grammar locking
    # nothing shipped because its topics never carried `locked`.
    builder_src = (ROOT / "build_apk_ui.py").read_text(encoding="utf-8")
    check("the offline boot loads vocab_use and listen_map with the rest",
          "loadJSON('vocab_use')" in builder_src and "loadJSON('listen_map')" in builder_src,
          "without them the offline gates have no Collections and no talk order")
    check("offline Vocab locks from the real Collections, not a stale global",
          "vocab_use.collections" in builder_src
          and "FluentifyOfflineUseFull" in builder_src
          and "(window.FluentifyOfflineUse || {})" not in builder_src,
          "reading a never-set global locked every domain in the APK")
    check("offline Grammar locks beyond the first two per level",
          "__offlineGrammarFull" in builder_src and "locked: true" in builder_src,
          "offline topics without the flag rendered every lesson open")
    check("jn-def'" not in src,
          "Say journey cards must not render an English definition line (Persian meaning + English example only)")
    _wordrow = fn_body(src, "wordRow")
    check("Say journey words carry no example line",
          _wordrow != "" and "example_en" not in _wordrow and "example_fa" not in _wordrow
          and "jn-ex" not in _wordrow,
          "a Say word stands with its Persian meaning only, no example sentence")
    check("body.kids #btoggle, body.kids #bpanel { display: none !important; }" in src,
          "the Books tile and panel must stay hidden in the kids header")
    check("the account tile stays pinned in the scrolling toolbar",
          re.search(r"#actoggle \{[^}]*position: sticky", src) is not None
          and "<span>Account</span>" in src and "actoggle: 'حساب'" in src
          and "actoggle: 'Account'" in src,
          "the last tile in a sideways strip is off-screen on a phone; adults "
          "lost their account door that way")
    # The pin rule carries no fill: `background: var(--surf-1)` in the base
    # #actoggle rule outranked every theme rule for .hbtn, so the tile kept
    # the pale default colour in dark mode and never showed the open state.
    _act = re.search(r"\n  #actoggle \{([^}]*)\}", src)
    check("the account tile follows the header theme",
          _act is not None and "background" not in _act.group(1)
          and ':root:not([data-theme="dark"]) body:not(.kids) #actoggle' in src
          and ":root[data-theme=\"dark\"] body:not(.kids) #actoggle" in src,
          "a solid fill on the pinned tile overrode the light glass and the "
          "dark tint, so the account tile ignored both themes and the open state")
    # The stories search pill sits in the story bar pinned strip. The bkpins
    # shorthand `margin: 0 0 6px` resets margin-inline-start from auto to 0, so
    # the pill hugged "All stories" on the left instead of the far side, as in
    # every other section header (justify-content: flex-end).
    check("the stories search pill stays on the far side of the story bar",
          re.search(r"\.bkpins \.stsearchrow \{[^}]*margin-inline-start: auto", src) is not None
          and ".stbar .stsearchrow {" in src
          and "margin-inline-start: auto" in src.split(".stbar .stsearchrow {", 1)[1].split("}", 1)[0],
          "the pinned-strip margin shorthand killed the auto start margin, so "
          "the search sat beside All stories instead of opposite it")
    check("the stories search field hides inside its pill",
          ".stbar .stsearchrow input" in src
          and ".stbar .stsearchrow.open input" in src,
          "without the pill input rules the open field kept the wide bar style")
    # The band switch cover: it must be opaque from its first frame and drawn
    # before anything paints the new room. A fade-in over the old page, or a
    # paint first and cover second, shows the adult room for a moment when a
    # learner goes kids to adults. The check is strict on purpose: the whole
    # switchBand body, then the cover-before-paint order in restart().
    _auth_ts = (ROOT / "web/app/src/account/Auth.ts").read_text(encoding="utf-8")
    _switch = re.search(r"function switchBand.*?\n  \}", _auth_ts, re.S)
    _restart = fn_body(_auth_ts, "restart")
    _cover = fn_body(_auth_ts, "coverScreen")
    _exp_ts = (ROOT / "web/app/src/account/Experience.ts").read_text(encoding="utf-8")
    check("the band switch draws its cover before it paints the new room",
          _switch is not None
          and _switch.group(0).strip() == ("function switchBand(next: any) {\n"
            "    const before = experience().current();\n"
            "    const target = next === 'kids' ? 'kids' : 'adults';\n"
            "    if (target === before) { paintAccount(); return; }\n"
            "    if (!restart(target)) paintAccount();\n"
            "  }")
          and "coverScreen(kids)" in _restart
          and _restart.index("coverScreen(kids)") < _restart.index("setBand")
          and _cover.index("appendChild") < len(_cover),
          "setBand repaints the page at once; the cover must already be on screen")
    check("the other reload paths draw the cover before they paint",
          "ports.auth().cover(current())" in _exp_ts
          and _exp_ts.index("cover(current())") < _exp_ts.index("location.reload", _exp_ts.index("function restart("))
          and _exp_ts.index("cover(current())") > _exp_ts.index("sessionStorage.setItem('fluentify.switching'", _exp_ts.index("function restart(")),
          "submitAge and onSignedIn painted the new room, then reloaded bare")
    check("the band switch cover has no fade in and no second kids copy",
          "animation: krFade" not in src
          and "@keyframes krFade" not in src
          and src.count(".krestart.kid {") == 1
          and "body.kids .krestart" not in src
          and "linear-gradient(160deg, #f8dcb4" in src
          and "var(--k-bg)" not in src.split(".krestart.kid {", 1)[1].split(".kcont")[0],
          "a fading cover showed the page underneath; a second kids copy drifts")
    check("the chat draft survives a market trip",
          "chatdraft" in Path(ROOT / "web/premium.js").read_text(encoding="utf-8")
          and "saveDraft" in src,
          "typed words must not be lost to a trip to the market")

    # Every section banner the page names must be a path the server will
    # actually serve: the brand route is whitelisted by name, and a banner
    # that is not in that list is a 404 image inside a section (this happened
    # with brand/hero/ on the first pass).
    hero_map = re.search(r"const HERO_IMG = \{(.*?)\n  \};", src, re.S)
    check("the section banners are declared", bool(hero_map))
    if hero_map:
        hero_paths = re.findall(r"'(brand/hero/[a-z]+\.jpg)'", hero_map.group(1))
        check("every section has a banner", len(hero_paths) >= 9,
              "a section without one opens on nothing")
        check("no banner is declared twice",
              len(hero_paths) == len(set(hero_paths)),
              "two sections sharing one picture reads as a placeholder")
        whitelist = re.search(r"re\.fullmatch\(r\"hero/\(\?:([^)]+)\)\\\.jpg\"", src)
        served = set((whitelist.group(1) if whitelist else "").split("|"))
        missing = [p for p in hero_paths if p.rsplit('/', 1)[1][:-4] not in served]
        check("the server serves every banner it is asked for", not missing,
              "the brand route whitelists names; " + ", ".join(missing) +
              " would be a 404 inside a section")
        for path in hero_paths:
            check("banner exists: " + path, (ROOT / path).exists(),
                  "the page names a picture the repository does not hold")

    check("the bbc list does not offer transcript downloads",
          "transcript_url" not in bbc and "Transcript" not in bbc,
          "a transcript button that opens a retired PDF reads as a broken app")

    # ------------------------------------------------------- the tile badge --
    # It was at top:-3px / inset-inline-end:-3px, which is outside a 46px
    # button - and being a <span> it inherited .hbtn span's overflow:hidden,
    # so the tile clipped it in half and it read as a sliver on the edge.
    rbadge = re.search(r"\n  \.rbadge \{(.*?)\n  \}", src, re.S)
    rb = re.sub(r"/\*.*?\*/", "", rbadge.group(1), flags=re.S) if rbadge else ""
    check("the tile badge sits inside its tile",
          not re.search(r"(top|inset-inline-end|right|left)\s*:\s*-\d", rb),
          "a negative offset puts it outside the button, where it is clipped "
          "into a sliver by the label's overflow:hidden")
    check("the tile badge overrides the label's ellipsis",
          "text-overflow: clip" in rb,
          ".hbtn span sets ellipsis and nowrap, which is for labels not counts")
    # The count of saved words went: every word already shows in Today's Words
    # and in Review, so a running total on the tile was a number about nothing.
    check("the review tile carries no saved-word count",
          'id="rbadge"' not in src and "Review.paintBadge" not in src,
          "a count of saved words duplicated what the Review panel showed")

    # ---------------------------------------------------------- the backdrop --
    # The drifting background layer had `filter: blur(40px) saturate(140%)` on
    # it. A filter on an animated element is re-rasterised every frame on a
    # full-viewport element, which on a phone is the most expensive thing the
    # page can do - and the gradients were already soft, so it bought nothing.
    # Put one back and the cost returns silently.
    css_blocks = re.findall(r"<style>(.*?)</style>", src, re.S)
    for block in css_blocks:
        for rule in re.findall(r"([^{}]+)\{([^{}]*)\}", block):
            selector, body = rule[0].strip(), rule[1]
            # the shorthand, not animation-name: the stylesheet only ever
            # uses the shorthand, and requiring both meant the check silently
            # skipped everything - verified by putting the blur back and
            # watching it pass
            if not re.search(r"(^|[;\s])animation(-name)?\s*:", body):
                continue
            if not re.search(r"(^|[;\s])filter\s*:", body):
                continue
            check(f"nothing both animates and filters: {selector[:40]}",
                  False,
                  "a filter on an animated element is re-rasterised every "
                  "frame; gradients fading to transparent need no blur")

    # the ambient motion rules the project holds itself to
    check("the backdrop respects prefers-reduced-motion",
          re.search(r"@media \(prefers-reduced-motion: reduce\)\s*\{[^}]*"
                    r"\.backdrop::before[^}]*animation: none", src, re.S)
          is not None,
          "decorative motion has to collapse for anyone who asked for it")

    # ------------------------------------------------------------ the flock --
    # The backdrop lived behind .app, which is 58-72% opaque and blurs
    # whatever is behind it - so on a phone, where .app is full-bleed, none of
    # it could be seen. The birds have to be a child of .app to show at all.
    check("the bird flock is inside the app frame",
          re.search(r'<div class="app">\s*<div class="flock"', src) is not None,
          "behind .app it is blurred by the glass and hidden on a phone, "
          "which is where it looked like there was nothing to see")
    flock = re.search(r"\n  \.flock \{(.*?)\n  \}", src, re.S)
    fb = re.sub(r"/\*.*?\*/", "", flock.group(1), flags=re.S) if flock else ""
    check("the flock cannot be clicked",
          "pointer-events: none" in fb,
          "a decorative bird that swallows a tap is a bug")
    check("the flock sits behind the conversation",
          re.search(r"z-index:\s*0", fb) is not None,
          "it is a background, not an overlay")
    wm = re.search(r"\.flock i\.wm \{(.*?)\n  \}", src, re.S)
    wb = wm.group(1) if wm else ""
    # The watermark was tuned for navy glass, where 6% white reads as a ghost.
    # The cream theme made it a white bird on white paper: invisible except its
    # dark eye, which sat mid-transcript and looked like a dead pixel. It is off
    # now, and this is what stops a later recovery of the old opacity from
    # bringing the dot back. The geometry checks below still guard the artwork
    # itself, so re-enabling it cannot reintroduce a different bird.
    check("the watermark is switched off on the paper theme",
          re.search(r"display:\s*none", wb) is not None,
          "a white bird on cream shows only its eye, which reads as a dead "
          "pixel in the middle of the conversation")
    check("the watermark still fades out instead of ending at an edge",
          re.search(r"-webkit-mask-image:\s*radial-gradient", src) is not None
          and re.search(r"mask-image:\s*radial-gradient", src) is not None,
          "without the radial mask it is a pale sticker on the conversation")

    # One mark. The six drifting ones read as clutter behind a transcript.
    flock_html = re.search(r'<div class="flock"[^>]*>(.*?)</div>', src, re.S)
    check("there is exactly one background mark",
          flock_html is not None
          and len(re.findall(r"<i\b", flock_html.group(1))) == 1,
          "a flock behind a conversation is clutter, not ambience")

    # The mascot is a picture now, cut once from one illustration by
    # tools/build_brand.py. "The same animal everywhere" is therefore a
    # property of the files the page names - not of SVG paths kept in sync by
    # hand. The boot screen used to carry a hand-redrawn copy of the header's
    # bird, and the two only stayed alike because a test compared geometry.
    # Only what is actually drawn - a src or a background url - so a comment
    # naming the source picture does not read as a third mascot.
    art = set(re.findall(r'(?:src="|url\(")brand/(fox-[a-z]+\.png)', src))
    check("the page names the brand pictures, not geometry of its own",
          art == {"fox-mark.png", "fox-face.png"},
          f"found {sorted(art)}: the header, the boot mark and the message "
          "avatars all come from tools/build_brand.py, or one surface quietly "
          "grows a second mascot")
    check("the boot mark and the watermark are the same picture",
          len(re.findall(r"brand/fox-mark\.png", src)) >= 2,
          "the loading screen and the background mark drawing different files "
          "is how two mascots start")
    # A half-finished swap leaves the old drawing behind: an SVG nobody
    # remembers painting, still on some surface. The learner's own marker is
    # deliberately still a drawn bird, so this looks for the old *mascot* - the
    # constant the message rows used - rather than for bird paths as such.
    check("the hand-drawn mascot is gone from the page",
          "const BIRD =" not in src
          and re.search(r'<img class="mface" src="brand/fox-face\.png"', src)
          is not None,
          "the tutor's avatar is the picture, not a second drawing that a later "
          "edit could switch back on")

    check("the flock collapses under prefers-reduced-motion",
          re.search(r"@media \(prefers-reduced-motion: reduce\) \{\s*\.flock i "
                    r"\{ animation: none", src) is not None,
          "six birds drifting forever is exactly what that setting is for")
    # Ambient motion is transform/opacity only, and slow. Scoped to the
    # decorative keyframes by name: a 180ms button bounce may legitimately
    # touch box-shadow, and a rule that flagged those would be a rule nobody
    # could satisfy. Also ignored where the value is 0 or none - a
    # `padding: 0` keyframe step changes nothing.
    AMBIENT = {"drift", "float1", "float2", "float3", "flyAcross",
               "driftBird", "flap"}
    ANIMATED_BAD = ("width", "height", "top", "left", "right", "bottom",
                    "background", "filter", "box-shadow", "margin", "padding")
    for name, body in re.findall(r"@keyframes\s+([\w-]+)\s*\{([\s\S]*?)\n  \}", src):
        if name not in AMBIENT:
            continue
        steps = re.findall(r"[;{]\s*([a-z-]+)\s*:\s*([^;}]+)", body)
        bad = sorted({prop for prop, val in steps
                      if prop in ANIMATED_BAD and val.strip() not in ("0", "0px", "none")})
        check(f"@keyframes {name} animates transform or opacity only",
              not bad,
              f"{', '.join(bad)} re-runs layout or paint on every frame")

        # The duration is on the rule that uses the animation, not inside the
        # keyframes - reading it from the body found nothing and skipped the
        # check entirely.
        secs = [float(x) for x in re.findall(
            rf"animation:\s*{re.escape(name)}\s+([\d.]+)s", src)]
        if secs:
            # min(), not max(): six birds share this keyframe, and taking the
            # slowest let one of them run at 4s without the check noticing.
            slowest = min(secs)
            check(f"@keyframes {name} stays in the ambient band",
                  slowest >= 18,
                  f"a {slowest}s cycle is below the project's 18-30s ambient "
                  "band; under that it reads as movement rather than drift")

    # Opening a panel leaves .chatwrap 0px tall. #chat cannot shrink below
    # its own padding - 20px plus 10px - so without clipping a 30px band of
    # transcript painted straight over the chips row. min-height:0 on #chat
    # does not fix it: a padding box is the floor a box can shrink to.
    wrap = re.search(r"\.chatwrap \{([^}]*)\}", src)
    wb = re.sub(r"/\*.*?\*/", " ", wrap.group(1), flags=re.S) if wrap else ""
    check("the transcript is clipped when a panel squeezes it to nothing",
          re.search(r"overflow:\s*hidden", wb) is not None,
          "opening a panel otherwise paints 30px of conversation across the "
          "chips row; the box cannot shrink below its padding")

    # ------------------------------------------------------------ density --
    # The ask was to make room for the material, not to make it smaller to
    # read. Padding and chrome were cut; type sizes were not, and these hold
    # that line so a later tidy-up cannot quietly undo it.
    # Every declaration in the cascade, not the first one found. .msg is
    # declared twice - 15px on the desktop and again on a phone - and a check
    # that took the first block passed happily when only the phone one was
    # shrunk to 13px, which is the device that actually shows it.
    def declared(sel: str, prop: str) -> list[float]:
        return [float(x) for x in re.findall(
            re.escape(sel) + r"\s*\{[^}]*?" + prop + r":\s*([\d.]+)px", src)]

    msg_fs = declared(".msg", "font-size")
    check("message text stays at 15px or larger everywhere",
          bool(msg_fs) and min(msg_fs) >= 15,
          f"{msg_fs}px: denser layout is not an excuse for smaller type")

    check("the composer reaches 16px on a phone so iOS does not zoom on focus",
          max(declared("#input", "font-size") or [0]) >= 16,
          f"{declared('#input', 'font-size')}px")

    # WCAG 2.5.8 asks for 24x24. The tiles went 44 to 38, which is well past
    # it and is what lets seven of them fit without a scroll strip.
    for sel, label in ((".hbtn", "panel tiles"), (".mic", "microphone")):
        ws, hs = declared(sel, "width"), declared(sel, "height")
        check(f"{label} stay above the WCAG 2.5.8 target minimum",
              bool(ws) and bool(hs) and min(ws) >= 24 and min(hs) >= 24,
              f"smallest declared {min(ws) if ws else '?'}x{min(hs) if hs else '?'}"
              ": below 24px is not a target, it is a guess")

    # The chrome is what was actually too big: 119px of header and 108px of
    # composer left barely two thirds of a phone for the conversation.
    # The send button is an icon button with an explicit box, so it no longer
    # sets the height of the row by min-height. What it must not do is grow:
    # the composer is one line whatever happens inside it.
    send_w, send_h = declared(".send", "width"), declared(".send", "height")
    check("the send button is a fixed square, not a floor for the row",
          bool(send_w) and bool(send_h)
          and max(send_w) <= 44 and max(send_h) <= 44,
          f"{send_w}x{send_h}: when it was 46px tall by min-height it set the "
          "height of the input and the microphone too")

    # ------------------------------------------------------ the composer field --
    # Copy and paste belong to the browser. The field is a real editable with
    # its own selection, and the only thing the page does is keep Enter sending
    # now that the field is a textarea: an <input> dropped the line breaks out
    # of every pasted paragraph before the value was even set.
    check("the composer keeps the line breaks a paste carries",
          '<textarea id="input" rows="1"' in src
          and '<input id="input"' not in src,
          "an <input> is one line by definition and throws the rest away")
    check("Enter sends and Shift+Enter is the newline",
          "if (ev.key === 'Enter' && !ev.shiftKey && !ev.isComposing" in src
          and "input.form.requestSubmit" in src,
          "a textarea does not submit its form on Enter, so nothing would send")
    check("the field is still one line tall",
          "resize: none; overflow-y: auto; overflow-x: hidden;" in src,
          "a paste longer than the line scrolls inside the box rather than "
          "pushing the transcript up")
    check("selection is stated on the field, not inherited and hoped for",
          "user-select: text; -webkit-user-select: text;" in src,
          "a reset or a platform skin must not take the caret menu away")
    # One paste listener now exists, on the composer, and it only schedules a
    # re-check: the text is still the browser's to insert. A handler that
    # preventDefaults the clipboard is the thing to watch for.
    spell_mod = src[src.index("const Spell = (() => {"):src.index("Spell.init();")]
    auth_ts = (ROOT / "web" / "app" / "src" / "account" / "Auth.ts").read_text(encoding="utf-8")
    check("no paste is refused anywhere but a password",
          "e.target.closest('[data-secret]')" in auth_ts
          and "addEventListener('paste', schedule)" in spell_mod
          and "preventDefault" not in spell_mod,
          "the clipboard is the browser's; a handler here would have to "
          "rebuild insertion, caret and state by hand")
    check("the placeholder stays on the one line the field shows",
          re.search(r"#input::placeholder \{[^}]*white-space: nowrap", src) is not None,
          "wrapped, it drew a second half-clipped line under the first")


    # ---------------------------------------------------------- the send-box fox --
    # The mascot climbs out of the message box. What makes that read as climbing
    # rather than as a picture parked above the composer is geometry: a band
    # whose bottom edge is the box's top edge, a clip on that band, and a fox
    # taller than it that starts entirely below the line. Every one of those is
    # a declaration someone could delete while "tidying", and the result would
    # still look plausible as a floating head.
    slot = re.search(r"\.foxslot \{([^}]*)\}", src)
    peek = re.search(r"\.foxpeek \{([^}]*)\}", src)
    head = re.search(r"\.foxhead \{([^}]*)\}", src)
    check("the fox has a band of her own in the composer",
          slot is not None and peek is not None and head is not None,
          "no .foxslot/.foxpeek/.foxhead: the mascot has nowhere to climb out of")
    check("the band clips, so nothing inside the box is ever drawn",
          bool(slot) and "overflow: hidden" in slot.group(1),
          "without the clip she hovers over the composer instead of rising out "
          "of it")
    check("the band sits on the box's lip, not above it",
          "calc(-1 * var(--fgap" in (slot.group(1) if slot else ""),
          "the form's gap would leave a strip of page between her chin and the "
          "box, which is the difference between emerging and floating")
    check("she starts below the clip and rises into it",
          bool(peek) and "translateY(100%)" in peek.group(1)
          and re.search(r"\.foxpeek\.on \{ transform: none; \}", src) is not None,
          "a fox that is simply placed there has nowhere to come from")
    check("she clears the pill's rounded end",
          bool(head) and re.search(r"left: (\d+)px", head.group(1)) is not None
          and int(re.search(r"left: (\d+)px", head.group(1)).group(1)) >= 26,
          "above the 26px corner the box's top edge falls away, and the cut at "
          "her chin would show daylight instead of the lip")

    fox_markup = re.search(r'<div class="foxslot"[^>]*>(.*?)</div>\s*</div>\s*</div>',
                           src, re.S)
    check("the fox in the box is a drawn ghost, not the brand face",
          fox_markup is not None and 'class="foxghost"' in fox_markup.group(1)
          and 'class="foxeyes"' in fox_markup.group(1)
          and 'brand/fox-face.png' not in fox_markup.group(1),
          "she is the mascot as a ghost - a white body, one mint line, two eyes - "
          "and the colorful picture stays in the header where it belongs")
    check("her glow is painted, not filtered",
          ".foxghost {" in src and "drop-shadow" not in
          src[src.index(".foxpic {"):src.index(".foxpic {") + 400],
          "a filter on an animated node is re-rasterised every frame, so the "
          "glow is a gradient behind the body instead")
    check("she is white and green in both themes",
          src.count("--ghost-body:") == 2 and src.count("--ghost-line:") == 2
          and src.count("--ghost-ink:") == 2,
          "the ghost's colors are declared with the palette, once per theme, "
          "not hard-coded into the drawing")
    check("the fox is decoration, and only her head answers a tap",
          '<div class="foxslot" aria-hidden="true">' in src
          and re.search(r"\.foxslot \{[^}]*pointer-events: none", src) is not None
          and re.search(r"\.foxhead \{[^}]*pointer-events: auto", src) is not None,
          "she is announced to no one, the band must not swallow a tap meant "
          "for the field under her, and the head is the one part that is a "
          "target")

    # A tap on her is a one-time joke: an upset face, a slow sink behind the
    # lip, then only her eyes - for the rest of the visit. Each piece of that
    # is a declaration, and each one would still "look plausible" if deleted.
    check("the upset face is drawn and hidden, not swapped in",
          re.search(r"\.foxbrow, \.foxfrown \{[^}]*opacity: 0", src) is not None
          and re.search(r"\.foxpeek\.upset \.foxbrow, \.foxpeek\.upset \.foxfrown "
                        r"\{ opacity: 1; \}", src) is not None
          and ".foxpeek.upset .foxsmile { opacity: 0; }" in src
          and "class=\"foxbrow\"" in src and "class=\"foxfrown\"" in src,
          "a face that is only in the CSS is a face nobody sees")
    # She ducks only as far as the top of her nose: her muzzle goes under the
    # lip, her eyes and the mint line of her head stay over it. The drop is a
    # measurement of the drawing, so it is asserted as one.
    check("she ducks exactly as far as the top of her nose",
          src.count("--foxdrop:") == 1
          and re.search(r"\.foxpeek \{ --foxdrop: 8px; \}", src) is not None,
          "a deeper drop takes the head down with the muzzle and leaves two "
          "dots on the box, with no face around them")
    check("the sulk settles at zero, so it cannot carry her eyes over the lip",
          re.search(r"@keyframes foxSulk \{.*?100% \{ transform: translateY\(0\) rotate\(0\); \}",
                    src, re.S) is not None,
          "the filler frame of a held animation is a transform like any other")
    check("her head, not just her eyes, is what stays above the box",
          re.search(r"\.foxpeek\.peeked \.foxhead \{[^}]*"
                    r"translateY\(var\(--foxdrop\)\)[^}]*"
                    r"transition: transform 1\.8s cubic-bezier\(\.4,\.05,\.2,1\)",
                    src) is not None
          and "foxeyemove" not in src,
          "eyes counter-moved out of the head float with no outline round "
          "them, which is what this used to do")
    check("the duck is slow and eased",
          src.count("transition: transform 1.8s cubic-bezier(.4,.05,.2,1);") == 1,
          "the only thing that moves is the head, so there is one curve")
    check("one tap, one sulk - and no second one",
          "head.addEventListener('pointerdown', upset, {once: true, passive: true});" in src
          and "if (!f || hid) return;" in src,
          "the guard is what makes a tap on the eyes that are left harmless")
    check("the sulk is memory only, never storage",
          not any(k in src[src.index("const ChatFox = (() => {"):
                             src.index("async function send(text)")]
                  for k in ("localStorage.", "sessionStorage.", "indexedDB.",
                            "document.cookie")),
          "a refresh has to bring the fox back")
    check("reduced motion reaches the same hidden state",
          "if (still()) { f.classList.add('peeked'); return; }" in src
          and re.search(r"@media \(prefers-reduced-motion: reduce\) \{.*?"
                        r"\.foxpeek\.peeked \.foxhead,", src, re.S) is not None,
          "the setting may take the movement, never the outcome")
    check("she is drawn before the box, so the box is the thing hiding her",
          src.index('id="chatfox"') < src.index('id="messageBox"'),
          "after the box she would paint over the input and the buttons")

    check("she climbs once the boot card is gone, not during it",
          "ChatFox.mount()" in boot_src
          and "const lift = kid ? 0 : 660;" in boot_src
          and boot_src.index("const lift = kid ? 0 : 660;") < boot_src.index("ChatFox.mount()"),
          "the only moment to meet her is the moment the page is handed over")
    check("a sent message earns a nod",
          "ChatFox.nod();" in src
          and src.index("add(text, 'user');") < src.index("ChatFox.nod();"),
          "the reaction has to follow the message that caused it")
    check("she ducks while dictation has words in its box",
          re.search(r"body\.stt-open \.foxpeek \{ transform: translateY\(100%\)", src)
          is not None,
          "the speech panel opens directly above the composer and she would sit "
          "on the words")
    check("the fox's idle motion switches off with prefers-reduced-motion",
          re.search(r"@media \(prefers-reduced-motion: reduce\) \{\s*"
                    r"\.foxpeek \{ transition: none; \}\s*"
                    r"\.foxhead, \.foxpic, \.foxeyes, \.foxhead\.nod,\s*"
                    r"\.foxshake, \.foxarm, \.foxhand, \.foxpoint, "
                    r"\.foxpointpaw \{ animation: none; \}",
                    src) is not None,
          "a companion that keeps bobbing after the setting is on is a "
          "companion nobody can switch off")
    # The hello is one timeline and the order is the whole of it: she arrives,
    # waves, points down at the box, and only then shakes her head. The delays
    # live in the CSS, so this reads them back and checks the arithmetic rather
    # than a fixed number: the point may not begin before the wave has finished,
    # and the shake may not begin before the point has.
    hello = re.search(r"\.foxpeek\.hello \.foxshake \{\s*animation:\s*"
                      r"foxReach [^;]*,\s*"
                      r"foxWaveBob ([\d.]+)s ([\d.]+)s [^;]*,\s*"
                      r"foxNo ([\d.]+)s ([\d.]+)s ", src)
    point = re.search(r"\.foxpeek\.hello \.foxpoint \{\s*"
                      r"animation: foxPoint ([\d.]+)s ([\d.]+)s ", src)
    ordered = False
    if hello and point:
        wave_start = float(hello.group(2))
        wave_len = float(hello.group(1))
        point_len = float(point.group(1))
        point_start = float(point.group(2))
        shake_start = float(hello.group(4))
        ordered = (point_start >= wave_start + wave_len - 0.05
                   and shake_start >= point_start + point_len - 0.05)
    check("the hello is reach, then wave, then the point, then the shake",
          ordered,
          "the wave has to finish before the point begins and the point before "
          "the head shake, or the three read as one noise")
    check("the pointing paw is hidden outside the hello and comes back to rest",
          re.search(r"\.foxpoint \{\s*opacity: 0;", src) is not None
          and re.search(r"@keyframes foxPoint \{.*?100% \{ opacity: 0;", src,
                        re.S) is not None,
          "a paw left hanging at the lip of the box after the hello would be a "
          "mistake a child reads as part of the fox")
    # She points with the paw the wave does not use, so the paw in the air is
    # never mistaken for the paw coming down, and the pointing hand keeps three
    # claws: a mitten with nothing on it reads as a thumb.
    point_group = src.split('class="foxpoint"', 1)[1].split("</g>\n            </g>", 1)[0]
    wave_seam = re.search(r'class="foxarmline"\s+d="M([\d.]+) ', 
                          src.split('class="foxarm"', 1)[1][:400])
    point_x = re.search(r'class="foxarmline"\s+d="M([\d.]+) ', point_group)
    check("she points with her other paw, not the one that waved",
          bool(wave_seam) and bool(point_x)
          and float(point_x.group(1)) < 30 < float(wave_seam.group(1)),
          "the pointing arm must be drawn on the side the wave arm is not")
    check("the pointing paw has three claws",
          point_group.count("<path d=\"") >= 3 and "foxclaws" in src,
          "a mitten with no claws on it reads as a thumb, not a paw")
    check("the waving hand starts and finishes hidden behind her body",
          ".foxarm {" in src
          and re.search(r"\.foxarm \{\s*opacity: 0;", src) is not None
          and src.index('class="foxarm"') < src.index('class="foxghost"'),
          "an arm drawn over the body is a line on her chest when it is not "
          "waving")
    check("the hello is a one-off, not a loop that hijacks every keystroke",
          "const HELLO_MS" in src
          and "if (f.classList.contains('hello')) return;" in src,
          "restarting the animation on input would make the composer twitch "
          "while a learner types")

    # -------------------------------------------------------------- borderless --
    # Seven outlined boxes in a row is a rack of buttons, not a toolbar, and
    # the same outline around the mic and the send button made the composer
    # read as three small boxes sitting inside a fourth. The states that used
    # to live on the outline have to be carried by fill and shadow instead, so
    # these checks test both halves of that: no outline, and a state that is
    # still readable without one.
    def border_px(sel: str) -> list[float]:
        """Declared border widths for a selector's own rules, in px.

        Matches the bare selector only: ".hbtn" at the start of a rule, so it
        picks up the base rule and the narrow-screen one while skipping
        ".hbtn:hover", ".hbtn i" and a scoped rule such as "body.kids .hbtn",
        which belongs to another experience and is not this toolbar.
        """
        out: list[float] = []
        for block in re.findall(r"(?m)^\s*" + re.escape(sel) + r"\s*\{([^}]*)\}", src):
            m = re.search(r"(?<!-)\bborder(?:-width)?\s*:\s*([^;]+)", block)
            if not m:
                continue
            for part in m.group(1).split():
                if part in ("none", "0"):
                    out.append(0.0)
                elif part.endswith("px"):
                    out.append(float(part[:-2]))
        return out

    # The theme change moved the toolbar the other way on purpose. On paper a
    # white tile needs its hairline to sit *on* the cream at all; without it
    # the seven buttons float as pale smudges. The composer's own controls stay
    # borderless, because they live inside a container that already has one -
    # that was the original complaint and it still holds. Each is asserted, so
    # neither decision can quietly spread to the other.
    ws = border_px(".hbtn")
    check("the top-bar tiles sit on one hairline",
          bool(ws) and max(ws) <= 1,
          f"{ws}: a white tile with no edge disappears into cream, and a "
          "heavy one turns the toolbar into a rack of boxes")
    for sel, label in ((".mic", "microphone"), (".send", "send button")):
        ws = border_px(sel)
        check(f"the {label} carries no border of its own",
              bool(ws) and max(ws) == 0,
              f"{ws}: three outlined controls inside an outlined composer "
              "read as a box inside a box")

    on = re.search(r"\.hbtn\.on\s*\{([^}]*)\}", src)
    check("the open section button still reads as open without its outline",
          on is not None and "background" in on.group(1)
          and "box-shadow" in on.group(1),
          "the border was doing that job: with no fill and no glow, the open "
          "panel looks exactly like the seven closed ones")

    # The microphone told four states apart with four border colors. Fill
    # alone has to carry them now, so they must differ by hue rather than by
    # a shade of the same blue - which is invisible to anyone who glances at
    # it, and "is it listening?" is exactly what a glance is asking.
    # The fills are tokens now, so the check resolves them in both themes
    # rather than reading a hex that may no longer be there. A state that
    # collapses onto another in the dark theme is the same bug as one that
    # collapses in the light theme, and only the light one used to be caught.
    root_block = re.search(r":root \{(.*?)\n  \}", src, re.S)
    dark_block = re.search(r'\[data-theme="dark"\]\s*\{(.*?)\n  \}', src, re.S)

    def token_table(block):
        if not block:
            return {}
        return {m.group(1): m.group(2) for m in
                re.finditer(r"(--[a-z0-9-]+):\s*(#[0-9a-fA-F]{3,8})", block.group(1))}

    def resolve(value, table):
        m = re.search(r"var\((--[a-z0-9-]+)\)", value or "")
        return table.get(m.group(1), "").lower() if m else (value or "").strip().lower()

    for theme, table in (("light", token_table(root_block)),
                         ("dark", token_table(dark_block))):
        mic_fills = {}
        for state, pat in (("idle", r"\.mic\s*\{"),
                           ("listening", r"\.mic\.rec\s*\{"),
                           ("unavailable", r"\.mic\[aria-disabled=.true.\]\s*\{")):
            m = re.search(pat + r"([^}]*)\}", src)
            bg = re.search(r"background:\s*([^;]+);", m.group(1)) if m else None
            mic_fills[state] = resolve(bg.group(1), table) if bg else None
        check(f"the microphone's {theme} states differ by color, not just brightness",
              all(mic_fills.values()) and len(set(mic_fills.values())) == 3,
              f"{mic_fills}: these were told apart by border color, which is gone")
    # The loader is in the markup rather than added by script: boot reads about
    # a megabyte of JSON, and a script-added overlay lands after the first long
    # frame - the blank screen it was meant to cover.
    # The markup is built from web/boot/shell.ts and inlined at its marker, so
    # the assertion is on the page that ships: the overlay has to be the first
    # thing inside <body>, not an element the script creates later.
    built_page = BUILT.read_text(encoding="utf-8") if BUILT.exists() else ""
    check("the boot overlay is in the markup, not injected by script",
          re.search(r"<body>\s*<div class=\"boot\"", built_page) is not None
          and "<!--__BOOT_MARKUP__-->" in src,
          "injected by script it appears after the first slow frame, which is "
          "the blank screen it exists to hide")
    # Four independent ways down. Any one of them failing still leaves the app
    # usable; all four failing is a blank screen with an animation on it.
    # "the boot finishing" is Boot.ready(), not Boot.hide(): the ordinary path
    # is the sections landing plus the floor having passed, and the overlay is
    # not allowed to go the moment the last read finishes.
    # A failure arms the exit at the floor instead of firing it: on a phone
    # the first seconds carry stray errors, and a loader that vanishes the
    # moment one lands reads as a flicker, not as six seconds.
    for label, pat in (
        ("the boot finishing", r"Boot\.ready\(\)"),
        ("an uncaught error", r"window\.addEventListener\(['\"]error['\"], onFail\)"),
        ("a promise rejection", r"window\.addEventListener\(['\"]unhandledrejection['\"], onFail\)"),
        ("a deadline", r"setTimeout\(hide, spanLeft\(CEILING_MS\)\)"),
    ):
        check(f"the boot screen always comes down on {label}",
              re.search(pat, boot_src) is not None,
              "a loader that cannot be dismissed is worse than no loader")
    check("the boot overlay is removed from the tree, not just faded",
          re.search(r"classList\.add\(['\"]gone['\"]\)[\s\S]{0,600}?removeChild\(el\)",
                    boot_src) is not None,
          "left in the tree it stays a full-screen element a later focus can "
          "land on, over a working page")
    # What the loader uncovers is the backdrop until the sheet has cleared, and
    # the fox and the composer focus land with the chatroom, not under the
    # rising sheet. Both are timed to the sheet's own travel.
    check("the chatroom opens after the boot sheet has shifted up",
          re.search(r"const lift = kid \? 0 : 660", boot_src) is not None
          and re.search(r"\}, lift\);", boot_src) is not None,
          "mounted at once, the welcome card and the fox play their entrance "
          "behind a loader that is still half over the chatroom")
    # The floor is the card's own time. It was cut to 0.9s when the measured
    # paint moved and the card held a finished app; the owner has since asked
    # for the six seconds back, so the screen is the opening the app intends
    # rather than a guard over a load. What must stay true is that it is a
    # floor and not a duration: the ceiling, the error paths and the readiness
    # check below still decide when the overlay may actually come down.
    floor = re.search(r"FLOOR_MS\s*=\s*(\d+)", boot_src)
    check("the boot card runs for the six seconds the owner asked for",
          floor is not None and int(floor.group(1)) == 6000,
          "the opening screen was cut to under a second and a half")
    check("the bar is synced to the six seconds, not to the reads alone",
          "timeShare" in boot_src and "effective" in boot_src
          and "Math.min(target, timeShare(now))" in boot_src,
          "early reads filled the bar to 100% long before the six seconds ended")
    check("the floor is a timer, not a promise",
          re.search(r"setTimeout\(\(\) => \{[\s\S]{0,80}?floorUp = true;"
                    r"[\s\S]{0,40}?maybe\(\);[\s\S]{0,20}?\}, spanLeft\(FLOOR_MS\)\)", boot_src)
          is not None,
          "awaited instead, one slow section extends the boot by its own time")
    # The clock used to start at navigationStart. On this phone the WebView
    # starts and parses a 2.5 MB page before the card paints, so the six
    # seconds were already spent: the card appeared at 0% and vanished at
    # once. The clock now starts at the frame the card is painted, so six
    # seconds is six seconds the learner can see.
    check("the boot clock starts at the card's first paint",
          "const CLOCK0 = performance.now()" in boot_src
          and "navEntry.startTime" not in boot_src
          and "spanLeft" in boot_src,
          "a clock tied to navigationStart is already spent by the time a "
          "phone paints the card")
    # Three conditions, and the third is the one the learner can see: the bar
    # has to have actually arrived at 100% before the overlay goes, or the
    # screen leaves mid-fill under a label that already said 100%.
    check("the boot waits for the sections as well as the floor",
          re.search(r"function maybe\(\) \{[\s\S]{0,80}?floorUp && dataIn && shown >= 1"
                    r"[\s\S]{0,20}?hide\(\);", boot_src)
          is not None,
          "either condition alone dismisses the screen before the app is usable, "
          "and the bar has to finish before the screen does")
    check("the boot deadline is short enough to be useful",
          (lambda m: m is not None and 8000 <= int(m.group(1)) <= 20000)(
              re.search(r"CEILING_MS\s*=\s*(\d+)", boot_src)),
          "boot reads about a megabyte of JSON; much past twenty seconds and "
          "the user is watching a spinner rather than watching it load")
    # The boot mark is the mascot, and it is named in the stylesheet rather
    # than in the markup: with no src on the image, a child's device never
    # asks for the adults' fox and cannot paint it for a frame while the card
    # is on screen. The file itself is still the shipped one, not a redrawing.
    check("the boot mark is the mascot picture, not a redrawing of it",
          re.search(r'<img class="boot-fox"(?![^>]*\ssrc=)[^>]*fetchpriority="high"',
                    boot_html) is not None
          and 'content: url("brand/kids-fox.png");' in boot_css,
          "the loading screen shows tools/build_brand.py's own file, and the "
          "child's frame must never show the adults' animal")
    # The chronograph was removed: it lived inside .boot-wait, which adults
    # hide (> *:not(.boot-adult)) and kids hide by band, so it painted for
    # nobody. Assert its absence instead of its transform-only keyframes.
    check("no dead chronograph is shipped on the loading page",
          "chSweep" not in boot_src and "chSub" not in boot_src
          and 'class="chrono"' not in boot_html,
          "a hidden dial that paints for nobody is dead weight on a cold "
          "start, and its markup sat inside the card adults never see")
    # The mascot herself does not move: she is a still image inside the ring,
    # the way the screen has always shown her.
    # The only animation left on her is the reduced-motion switch-off.
    noisy = [r for r in re.findall(r"\.boot-fox-bob \{[^}]*\}", boot_css)
             if re.search(r"animation:\s*(?!none\b)\S", r)]
    check("the fox in the loading circle holds still",
          "bootBob" not in boot_css and not noisy,
          "the loading screen's fox must not walk, bob or drift")
    check("the boot animation collapses under prefers-reduced-motion",
          re.search(r"@media \(prefers-reduced-motion: reduce\)[\s\S]{0,1400}?"
                    r"\.boot-in::after \{ animation: none", boot_css) is not None,
          "an endless sweep is what that setting is for")
    # The loading page's own row is the loader: the bar the drawings show, the
    # bead that rides its filled end and the number under it - all three built
    # in markup rather than painted into the artwork.
    # The chronograph is the child's card; the adults' page is the row the two
    # drawings show, built in markup. Neither is a spinner, and the adult
    # block comes before the child's card in the markup.
    check("the loader is the bar the drawings show, not a spinner",
          'class="progress-track"' in boot_html and 'id="bootfilladult"' in boot_html
          and 'class="boot-bead"' in boot_html and 'id="bootpctadult"' in boot_html
          and "chrono" not in boot_html,
          "the loading page's bar, bead and number have to be the loader")
    # The exit is part of the loader: the whole sheet travels up and off the
    # screen, and the app opens behind it once it has cleared. Cancelled by
    # reduced motion.
    #
    # It used to be a clip-path mask closing from the bottom edge, which cuts
    # what is inside it: the card's lower half and the progress bar were sliced
    # off mid-flight while the chatroom showed through the gap. The check pins
    # the travel and the absence of that mask, not just "a keyframe exists".
    check("the boot leaves by lifting the whole sheet off the app",
          "@keyframes bootCurtain" in boot_css
          and "translate3d(0, -101%, 0)" in boot_css
          and "clip-path: inset(0 0 100% 0)" not in boot_css
          and "@keyframes bootSettle" in boot_css
          and re.search(r"app\.classList\.add\(['\"]boot-settle['\"]\)", boot_src) is not None,
          "a plain fade is the thing the cinematic exit replaces, and a mask "
          "inside the sheet clips the card instead of moving it")
    # A stray keyframe step - a "50% { ... }" left behind when its @keyframes
    # was deleted - silently swallows the rule written after it. That is how the
    # brand block lost display:grid and text-align:center, which left the
    # English line and the Persian one aligned to opposite edges of one box.
    # ...and the loading page's own stylesheet, which is built from
    # web/boot/shell.ts and no longer sits inside this <style> block. A stray
    # step in it swallows the boot rule written after it just the same.
    css_only = re.sub(r"/\*[\s\S]*?\*/", " ",
                      re.search(r"<style[^>]*>([\s\S]*?)</style>", src).group(1)
                      + "\n" + boot_css)
    stack, stray = [], []
    for tok in re.finditer(r"([^{}]*)([{}])", css_only):
        head, brace = tok.group(1).strip(), tok.group(2)
        if brace == "{":
            if re.fullmatch(r"(from|to|\d+(?:\.\d+)?%)", head) and not (
                    stack and stack[-1].startswith("@keyframes")):
                stray.append(head)
            stack.append(head)
        elif stack:
            stack.pop()
    check("no keyframe step sits outside its @keyframes",
          not stray,
          f"{len(stray)} orphan step(s) would swallow the rule that follows")
    # Centring has to be said for the Persian line as well as the block: rtl on
    # its own aligns it to the far edge, which reads as a second column.
    check("the adults' title and sentence are centred on the card",
          re.search(r"\.bm-glass \{[^}]*align-items:\s*center", boot_css) is not None
          and re.search(r"\.bm-tag \{[^}]*text-align:\s*center", boot_css) is not None,
          "a wide wordmark and a left sentence do not sit on the same axis")

    # ----------------------------------------------------------- stickers --
    # Content lives in foxes.json, not in code. That is the rule the whole
    # project follows, and a picker with its artwork hardcoded here would break
    # it while looking like the feature works.
    check("the sticker catalog is a data file, not code",
          re.search(r"loadJSON\('foxes'\)", src) is not None
          and "😀" not in src,
          "adding a sticker must be an edit to foxes.json, never to webapp.py")
    check("the sticker button is wired to the panel it controls",
          re.search(r'id="stickerbtn"[^>]*aria-controls="stickerpanel"', src) is not None
          and re.search(r"id='stickerpanel'|getElementById\('stickerpanel'\)", src) is not None,
          "aria-controls has to point at something that exists")
    # A sticker is a picture, so it travels as a token and is painted back on
    # render: a picker that inserted a token nothing expanded would look for
    # all the world like it worked, right up to the moment the message sent.
    check("the sticker token is expanded when a message is rendered",
          "function stickerize(" in src
          # the renderer must call stickerize somewhere in its own body;
          # pinning the exact call chain made a correct change fail twice
          and re.search(r"function renderText\([\s\S]{0,700}?stickerize\(", src)
          is not None,
          "[fox:id] would sit in the bubble as text")
    check("the sticker catalog is registered before it is drawn",
          "function registerFoxes(" in src and "registerFoxes(data.stickers)" in src,
          "a sticker already in the transcript would never paint")
    check("the picker inserts a token rather than a single character",
          re.search(r"insert\('\[fox:' \+ t\.dataset\.fox \+ '\]'\)", src) is not None,
          "the tile no longer inserts the sticker it shows")
    check("the picker reports its open state",
          re.search(r"els\.btn\.setAttribute\('aria-expanded'", src) is not None,
          "a button that opens something should say whether it is open")
    # Escape and an outside click both have to close it, or on a phone it is
    # a panel in the way with no obvious way out. Every document keydown
    # handler is examined, not just the first: the search field has its own
    # Escape branch, so searching the source for the key anywhere passed even
    # with the document-level handler deleted.
    handlers = re.findall(
        r"document\.addEventListener\('keydown',[\s\S]{0,400}?\n    \}\)", src)
    outside = "els.panel.contains(ev.target)" in src
    check("the picker closes on Escape and on an outside click",
          any("Escape" in h and "close()" in h for h in handlers) and outside,
          "either route alone leaves the other open, and on a phone that is a "
          "panel sitting over the composer with no way out of it")
    check("the picker returns focus to the composer when it closes",
          re.search(r"function close\(\)[\s\S]{0,400}?els\.input\.focus\(\)", src) is not None,
          "focus left on a hidden button is a keyboard trap")
    # The picker used a \w-ish character class to split the query; \w is
    # ASCII-only, so a Farsi search matched nothing. The sticker search
    # compares lowered substrings instead, which is Unicode-correct without a
    # pattern at all - but that is only true if the words in the haystack
    # include the Persian, so both halves are asserted.
    match_fn = next((l for l in src.splitlines() if "const hay = norm(" in l), "")
    check("the sticker search is fed the Persian name and the keywords",
          "s.fa" in match_fn and "s.kw" in match_fn,
          "the Farsi name of each sticker has to be searchable")
    check("the sticker search compares substrings, not a \\w class",
          ".includes(word)" in src,
          "a search that goes through \\w cannot match Persian at all")
    check("every sticker tile carries an accessible name",
          re.search(r"b\.setAttribute\('aria-label', label\)", src) is not None,
          "a grid of unlabelled pictures is a wall of nothing to a screen reader")

    # The catalog itself. Its SVGs are inserted with innerHTML, so the file is
    # the thing that has to be well-formed: a stray <script> pasted into one
    # entry would be code execution on every page that draws a fox.
    import json as _json
    try:
        foxes = _json.loads((ROOT / "foxes.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        foxes = None
        check("foxes.json is readable", False, str(exc))
    if foxes:
        rows = foxes.get("stickers") or []
        check("the sticker set has enough faces to be a picker", len(rows) >= 8,
              f"only {len(rows)} stickers")
        # The reference sheet is 36 drawings, six rows of six. The picker
        # shipped twelve of them once - the sheet was the spec and half of it
        # was missing, which no "is it a picker at all" check can see.
        check("the picker carries the whole sheet", len(rows) == 36,
              f"{len(rows)} stickers: the sheet has 36 drawings")
        ids = [r.get("id") for r in rows]
        check("every sticker id is unique", len(set(ids)) == len(ids),
              f"duplicates in {ids}")
        bad_id = [i for i in ids if not re.fullmatch(r"[a-z0-9-]+", str(i))]
        check("every sticker id survives the [fox:id] token", not bad_id,
              f"{bad_id} would never render: the token is [a-z0-9-] only")
        for r in rows:
            where = r.get("id", "?")
            check(f"sticker {where} is complete",
                  bool(r.get("name") and r.get("fa") and r.get("kw") and r.get("svg")),
                  "a sticker without a name, a Persian name, keywords or artwork")
            art = str(r.get("svg") or "")
            check(f"sticker {where} carries only drawing markup",
                  "<script" not in art and "<foreignObject" not in art
                  and not re.search(r"\son[a-z]+\s*=", art)
                  and "href=" not in art,
                  "it is inserted with innerHTML, so a script or an href in "
                  "it would run")
            check(f"sticker {where} stays inside its own box",
                  'viewBox="0 0 64 64"' not in art,
                  "the 64x64 viewBox belongs on the wrapper the page draws")

    # ------------------------------------------------------------- color --
    # Contrast has to be computed, not eyeballed. The learner bubble was
    # indigo->violet and two of its three stops sat under 4.5:1 against the
    # white 15px text - 4.28 and 3.96 - and had been shipped that way. A
    # check that only asked "is this a hex color" would have passed it.
    def lum(c: str) -> float:
        c = c.lstrip("#")
        if len(c) == 3:
            c = "".join(x * 2 for x in c)
        ch = [int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)]
        f = lambda v: v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
        return 0.2126 * f(ch[0]) + 0.7152 * f(ch[1]) + 0.0722 * f(ch[2])

    def ratio(a: str, b: str) -> float:
        la, lb = lum(a), lum(b)
        hi, lo = max(la, lb), min(la, lb)
        return (hi + 0.05) / (lo + 0.05)

    # The learner bubble is navy with cream text on the paper theme.
    bubble_text = "#fdf7ea"
    for name in ("user1", "user2", "user3"):
        m = re.search(r"--" + name + r":\s*(#[0-9a-fA-F]{3,6})", src)
        if m:
            check(f"--{name} clears AA against the bubble text",
                  ratio(m.group(1), bubble_text) >= 4.5,
                  f"{m.group(1)} is {ratio(m.group(1), bubble_text):.2f}:1 on "
                  "the bubble text color, under the 4.5 that 16px body text "
                  "needs")

    # The section accents are text-colored on the paper base, so they owe it
    # the same 4.5. One is open at a time, but each is still read as text.
    # The base is read from the stylesheet rather than written here: a literal
    # copy of it survived two palette changes and kept testing the wrong paper.
    base = re.search(r"--base:\s*(#[0-9a-fA-F]{6})", src)
    base = base.group(1) if base else "#faf4e8"
    for name in ("teal", "cyan", "violet", "indigo", "amber", "rose"):
        m = re.search(r"--" + name + r":\s*(#[0-9a-fA-F]{3,6})", src)
        if m:
            check(f"--{name} clears AA on the paper base",
                  ratio(m.group(1), base) >= 4.5,
                  f"{m.group(1)} is {ratio(m.group(1), base):.2f}:1 on {base}")

    # The two speakers have to stay separable at a glance. Navy-on-cream made
    # the hue test wrong - both sides share the theme's ink - so what is
    # checked now is the thing the eye actually uses: one bubble is dark and
    # the other is paper.
    card = re.search(r"--card:\s*(#[0-9a-fA-F]{6})", src)
    card = card.group(1) if card else "#fffcef"
    m = re.search(r"--user1:\s*(#[0-9a-fA-F]{6})", src)
    if m:
        check("the learner bubble separates from the tutor's paper card",
              ratio(m.group(1), card) >= 3,
              f"{m.group(1)} is {ratio(m.group(1), card):.2f}:1 against the "
              "tutor card: the two speakers would read alike")

    # ---------------------------------------------------- the dark theme --
    # The dark palette is held to the light palette's standard, not to a
    # looser one: a second theme is where contrast usually rots, because the
    # rules that were measured were measured on cream.
    dark = re.search(r'\[data-theme="dark"\]\s*\{(.*?)\n  \}', src, re.S)
    check("the dark theme is a block a reader can find", dark is not None,
          "no [data-theme=\"dark\"] block: the switch would change one "
          "attribute and nothing else")
    if dark:
        block = dark.group(1)

        def dark_of(name):
            m = re.search(r"--" + name + r":\s*(#[0-9a-fA-F]{3,6}|rgba\([^)]*\))", block)
            return m.group(1) if m else None

        def lum_of(c: str) -> float:
            if c.startswith("rgba") or c.startswith("rgb"):
                parts = re.findall(r"[\d.]+", c)[:3]
                ch = [float(x) / 255 for x in parts]
            else:
                hexv = c.lstrip("#")
                if len(hexv) == 3:
                    hexv = "".join(x * 2 for x in hexv)
                ch = [int(hexv[i:i + 2], 16) / 255 for i in (0, 2, 4)]
            f = lambda v: v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
            return 0.2126 * f(ch[0]) + 0.7152 * f(ch[1]) + 0.0722 * f(ch[2])

        def dark_ratio(a: str, b: str) -> float:
            la, lb = lum_of(a), lum_of(b)
            hi, lo = max(la, lb), min(la, lb)
            return (hi + 0.05) / (lo + 0.05)

        dbase = dark_of("base")
        dcard = dark_of("card")
        check("the dark page and card are both declared",
              dbase is not None and dcard is not None,
              "a surface one theme forgot is a surface that stays cream")
        check("the dark page is near-black, never black",
              lum_of(dbase) > 0.004,
              f"{dbase} is black enough to halo light text: the complaint a "
              "dark theme exists to answer")
        check("the dark card is lifted above the dark page",
              lum_of(dcard) > lum_of(dbase),
              "elevation in dark is shown by a lighter surface; a card the "
              "same value as the page has no edge at all")
        if dbase:
            for name in ("ink-1", "ink-2", "ink-3", "ink-4"):
                val = dark_of(name)
                check(f"dark --{name} clears AA on the dark page",
                      val is not None and dark_ratio(val, dbase) >= 4.5,
                      f"{val} is {dark_ratio(val, dbase):.2f}:1 on {dbase}"
                      if val else f"no dark --{name}")
            for name in ("teal", "cyan", "violet", "indigo", "amber", "rose"):
                val = dark_of(name)
                check(f"dark --{name} clears AA on the dark page",
                      val is not None and dark_ratio(val, dbase) >= 4.5,
                      f"{val} is {dark_ratio(val, dbase):.2f}:1 on {dbase}"
                      if val else f"no dark --{name}")
            for name in ("gold-ink", "green-ink", "red-ink", "pink-ink",
                         "purple-ink", "navy-ink", "blue-ink"):
                val = dark_of(name)
                check(f"dark --{name} is legible on a dark card",
                      val is not None and dark_ratio(val, dcard) >= 4.5,
                      f"{val} is {dark_ratio(val, dcard):.2f}:1 on {dcard}"
                      if val else f"no dark --{name}")
            # The learner's bubble in dark is a *raised* fill rather than a dark
            # one: #26395c on #232833 is a 1.6:1 step, and demanding 3:1 there
            # would mean either a pale bubble that stops looking like the
            # learner's own side or a page lifted until it is not dark. What
            # has to hold is that the fill is above the card, is cooler than
            # it, and carries cream text at AA.
            for name in ("user1", "user2", "user3"):
                val = dark_of(name)
                check(f"dark --{name} is a raised fill above the dark card",
                      val is not None and lum_of(val) > lum_of(dcard)
                      and dark_ratio(val, dcard) >= 1.3,
                      f"{val} is {dark_ratio(val, dcard):.2f}:1 on {dcard}"
                      if val else f"no dark --{name}")
                check(f"dark --{name} carries the cream bubble text",
                      val is not None and dark_ratio("#fdf7ea", val) >= 4.5,
                      f"cream on {val} is {dark_ratio('#fdf7ea', val):.2f}:1")

        # Every rung of the ladder has to exist on both sides, or a surface
        # silently keeps its light value in the dark theme.
        ladder = [n for n in ("surf-1", "surf-2", "surf-3", "surf-4", "surf-5",
                              "surf-6", "raise", "raise-2", "line-soft",
                              "line-strong", "edge-light", "chat-bg", "ink-1",
                              "ink-2", "ink-3", "ink-4", "ink-5", "on-fill",
                              "gold-ink", "green-ink", "red-ink", "pink-ink",
                              "purple-ink", "blue-ink", "navy-ink", "fill-navy",
                              "fill-navy2", "fill-navy3", "fill-slate",
                              "send-1", "send-2", "wash-amber", "wash-rose",
                              "wash-ice", "wash-leaf", "wash-violet",
                              "gold-line", "focus", "btn-fill", "mask",
                              "lift", "lift-soft", "lift-warm", "glint",
                              "glint-soft", "tile-bot", "tile-bot-edge")]
        root = re.search(r":root \{(.*?)\n  \}", src, re.S)
        root_src = root.group(1) if root else ""
        missing = [n for n in ladder
                   if not re.search(r"--" + n + r":", root_src)
                   or not re.search(r"--" + n + r":", block)]
        check("every rung of the theme ladder is defined in both themes",
              not missing, f"{missing} exists on one side only")

        # The whole point of the pass: no rule may carry a color of its own.
        # A literal that escapes the tokens is a rule that stays cream in the
        # dark theme, and there is no way to find it by reading.
        # The kids block is a light palette on purpose, and it only ever
        # applies with body.kids on the body, so its translucent whites are
        # not a theme leak: no adult rule can reach them. It is cut out of the
        # scan here, beside the two palette blocks, rather than special-cased
        # rule by rule.
        scan = src
        if "FLUENTIFY KIDS" in scan:
            k0 = scan.index("FLUENTIFY KIDS")
            k1 = scan.index("11. the lot, off", k0)
            scan = scan[:k0] + " " + scan[k1:]
        outside = re.sub(r"/\*.*?\*/", " ", scan, flags=re.S)
        outside = outside[outside.index("<style>"):outside.index("</style>")]
        outside = re.sub(r":root \{.*?\n  \}", " ", outside, flags=re.S)
        outside = re.sub(r'\[data-theme="dark"\]\s*\{.*?\n  \}', " ", outside, flags=re.S)
        outside = re.sub(r"/\*.*?\*/", " ", outside, flags=re.S)
        stray = sorted(set(re.findall(r"#[0-9a-fA-F]{3,8}\b", outside)))
        check("no rule outside the two palette blocks hard-codes a color",
              not stray,
              f"{stray} would keep its light value in the dark theme")

        # A translucent white is a surface too, and a surface that stays 78%
        # white stays a light card carrying dark-theme text: the grammar lesson
        # was a lavender slab under pale blue words, and no hex was involved.
        # Any translucent white or cream a rule paints has to come from a token
        # that knows which theme it is in.
        leaks = set()
        for prop, val in re.findall(r"([a-zA-Z-]+)\s*:\s*([^;{}]+)", outside):
            if not prop.startswith("background"):
                continue
            for alpha in re.findall(
                    r"rgba\(\s*255\s*,\s*(?:255\s*,\s*255|252\s*,\s*239)\s*,"
                    r"\s*(0?\.\d+|1)\s*\)", val):
                if float(alpha) >= .2:
                    leaks.add(f"{prop}: {val.strip()[:64]}")
        check("no rule paints a bright translucent white or cream of its own",
              not leaks,
              f"{sorted(leaks)} is a light surface on a dark page")

    # ------------------------------------------------- the account panel --
    # The actions fell below the panel's own box once the appearance block was
    # added above them, and the panel clips: "Save name" was not scrolled out
    # of reach, it was simply not there. Two rules keep that from returning.
    panel_rule = re.search(r"#acpanel\.open\s*\{([^}]*)\}", src)
    check("the account panel keeps a pad clear of its own fade",
          panel_rule is not None
          and re.search(r"padding-bottom:\s*(\d+)px", panel_rule.group(1)) is not None
          and int(re.search(r"padding-bottom:\s*(\d+)px", panel_rule.group(1)).group(1)) >= 22,
          "the panel fades its last 22px, so a row with no pad under it is "
          "painted at zero opacity")
    check("the account panel is taller than it was, not shorter",
          panel_rule is not None and "max-height" in panel_rule.group(1),
          "a fixed 70% clipped the actions; the height has to be a clamp")
    paint = re.search(r"function paintAccount\([^)]*\) \{(.*?)\n  \}", auth_ts, re.S)
    body_tpl = paint.group(1) if paint else ""
    actions_at = body_tpl.find('class="ac-actions"')
    check("the account panel still draws its actions",
          actions_at != -1,
          "the panel's buttons have to be in the markup it repaints")
    check("the account panel is right to left",
          'id="acpanel" dir="rtl" lang="fa"' in src
          and 'id="acbody" dir="rtl" lang="fa"' in src
          and "#acpanel {" in src and "direction: rtl;" in src,
          "the account follows the Persian structure: right to left")
    check("the version block is named for the app version",
          "نسخه برنامه" in auth_ts and "نسخهٔ فلوئنتی‌فای" not in auth_ts,
          "the block names the app version, not Fluentify in Persian")
    # The settings list: eight destinations, in this order, in three groups.
    order = ["برنامه روزانه من", "بازارچه", "تنظیمات پایه", "شخصی‌سازی نمایش",
             "پیام‌ها و یادآوری‌ها", "دعوت از دوستان",
             "پشتیبانی و راهنمایی", "داستان ما"]
    found = [auth_ts.find(lbl) for lbl in order]
    check("the settings list holds the eight destinations in order",
          all(i >= 0 for i in found) and found == sorted(found),
          f"the reference order is {order}, the source has {found}")
    menu = auth_ts[auth_ts.index("const AC_MENU"):auth_ts.index("const AC_TITLE")]
    check("every destination appears once and the list is grouped",
          all(menu.count("'" + lbl + "'") == 1 for lbl in order)
          and "ac-grouph" not in auth_ts and "ac-grouph" not in src
          and "هر وقت خواستی عوض کن" not in auth_ts,
          "a menu row is drawn twice, or a group heading is still there")
    check("the settings rows are right to left with a colour badge on the right",
          "#acpanel .ac-row {" in src and "text-align: right" in
          src[src.index("#acpanel .ac-row {"):src.index("#acpanel .ac-row {") + 500]
          and "#acpanel .ac-ico {" in src and "border-radius: 13px" in
          src[src.index("#acpanel .ac-ico {"):src.index("#acpanel .ac-ico {") + 300]
          and "--ac-1:" in src and "--ac-8:" in src,
          "a settings row is left aligned, or its badge lost its own colour")
    # Every block the panel already had still exists, once, inside a page.
    for needle, what in (
        ('ac-stat', "the study numbers are gone"),
        ('growth-footer', "the terrarium on the daily page is gone"),
        ('ac-avatars', "the face picker is gone"),
        ('ac-versions', "the room switch is gone"),
        ('id="acpass"', "the password form is gone"),
        ('data-theme-set="light"', "the theme switch is gone"),
        ('data-ac="signout"', "sign out is gone"),
    ):
        check(what, auth_ts.count(needle) >= 1 and needle in auth_ts,
              f"{needle} has to stay in the panel it was moved inside")
    home_goal_ts = (ROOT / "web" / "app" / "src" / "home" / "Home.ts").read_text(encoding="utf-8")
    check("the daily page and Home write the one goal store",
          "read('fluentify.home.goal.v1', null)" in auth_ts
          and "write('fluentify.home.goal.v1', {minutes: n})" in auth_ts
          and "selectGoal" in auth_ts
          and "write(GOAL_KEY, {minutes: m})" in home_goal_ts,
          "the daily choices or the shared goal store are gone")
    check("the daily goal is a length of time, not a number of days",
          "const GOAL_MINUTES = [5, 10, 15, 30, 60];" in home_goal_ts
          and "{minutes: m}" in home_goal_ts and "days: n" not in home_goal_ts
          and "days: n" not in auth_ts,
          "a page still writes a weekly count of days")
    check("the daily goal is five ranks, marked and named, and the study report stays gone",
          all(f"title: '{name}'" in auth_ts for name in
              ("آغازگر", "استوار", "مصمم", "پیشتاز", "شکست‌ناپذیر"))
          and all(f"minutes: {m}" in auth_ts for m in (5, 10, 15, 30, 60))
          and 'data-ac="goal-min"' in auth_ts and "ac-goalopt" in auth_ts
          and "ac-goalico" in auth_ts and "کارنامهٔ مطالعه" not in auth_ts,
          "a daily-goal rank is missing, or the study report came back")
    check("the repeated-mistake sheet lives on Home, not in settings",
          'id="hslip"' in home_goal_ts and "slipCard" in home_goal_ts
          and "اشتباه‌های تکرارشده" in home_goal_ts
          and "acslip" not in auth_ts and "اشتباه‌های تکرارشده" not in auth_ts
          and "slip: () => Slip," in src and ".hsliprow {" in src
          and "document.getElementById('hslip')" in src,
          "the sheet is still in settings, or Home never drew it")
    check("the terrarium grows on every open, small, at the left, on the bottom edge",
          "growthBlock()" in auth_ts and "goalProgress" not in auth_ts
          and "goal-terrarium" in auth_ts and "terrarium-svg" in auth_ts
          and "growth-footer" in src and "margin-top: auto" in src
          and "justify-content: flex-end" in src and "align-items: flex-end" in src
          and "max-width: 176px" in src
          and "clip-path=\"url(#acInsideVase)\"" in auth_ts,
          "the terrarium does not grow on open, is not at the visual left in this RTL page, is not small, or is not seated on the bottom edge")
    check("the plant twists out of the vase while its soil stays inside",
          "M233 35 C247 21" in auth_ts and "M199 57 C180 60" in auth_ts
          and "M218 12 Q225 -2" in auth_ts
          and 'viewBox="0 -6 420 316"' in auth_ts,
          "the leaves stop under the rim, so the plant never rises out of the vase")
    check("the daily page grows one plant, the terrarium, not two",
          "sproutBlock" not in auth_ts and "ac-sprout" not in auth_ts
          and "ac-sprout" not in src and "ac-subhead-end" not in src
          and "goal: acSub(AC_TITLE.goal, goalPage)," in auth_ts,
          "the title sprout came back, so the daily page carries two plants")
    check("the redundant weekly-review count note stays gone",
          "learned items. It needs five" not in (ROOT / "web" / "app" / "src" / "home" / "Home.ts").read_text(encoding="utf-8")
          and "'note.weekly':" not in (ROOT / "web" / "app" / "src" / "home" / "terms.ts").read_text(encoding="utf-8"),
          "the not-enough weekly review note came back")
    home_badges = (ROOT / "web" / "app" / "src" / "home" / "Home.ts").read_text(encoding="utf-8")
    check("the badges live on Home, not in the account",
          "ac-badges" not in auth_ts and "badgeHTML" not in auth_ts
          and "from './badges'" in home_badges
          and "hbadges" in home_badges,
          "the badge list has to move whole, not be copied")
    check("the way back points right in the Persian page",
          'class="ac-back"' in auth_ts and "M5 12h13M12 5.5 18.5 12 12 18.5" in auth_ts,
          "the back arrow has to point to the right")
    check("the version switch sits under the profile",
          "title + hero + versionBlock(account) + acMenu()" in auth_ts,
          "the version switch has to be visible on the settings root")
    check("opening the panel returns to the settings root",
          "acpanel: () => { if (window.Auth && window.Auth.openSettings)" in src
          and "openSettings," in auth_ts,
          "the panel would open on the destination left behind")
    home_ts = (ROOT / "web" / "app" / "src" / "home" / "Home.ts").read_text(encoding="utf-8")
    check("the adults home has no Today's English card",
          "todayCard(" not in home_ts and "htoday" not in home_ts,
          "Today's English stays in its own section only")
    check("home counts no daily items anywhere",
          all(x not in home_ts for x in (
              "dailyDays", "AdultsUI.today", "todayActions", "goal.daily",
              "Today’s goal", "First daily item", "Daily English", "daily item",
              "name=\"daily\"", ".done)) list", "DailyLike")) and
          "Activities a day" not in home_ts and 'id="first"' not in home_ts,
          "the goal, milestones and insights must not count Today's English")
    check("the Today panel itself is untouched",
          'id="dpanel"' in src,
          "the daily section must still exist")
    check("home shows one This week block, not two",
          "insight.week" not in home_ts
          and "insight.week" not in (ROOT / "web" / "app" / "src" / "home" / "terms.ts").read_text(encoding="utf-8")
          and "head('week'" in home_ts,
          "the insight above Balance repeated the week card")
    today_tsx = (ROOT / "web" / "app" / "src" / "today" / "Today.tsx").read_text(encoding="utf-8")
    check("the Today facts are rows, and the every-day heading is gone",
          "Three things, every day" not in today_tsx
          and 'className="dh"' not in today_tsx
          and "#dpanel .dh {" not in src
          and "met today" in today_tsx and "days in a row" in today_tsx
          and "still to meet" in today_tsx
          and "flex; align-items: center; gap: 12px" in src,
          "three numbers side by side leave the third one cut off on a phone")

    # ------------------------------------------------------- the switch ----
    # The switch lives in the account panel now. The header tile is gone, so
    # there is exactly one place to change the theme and it is next to the
    # account that owns it.
    check("the theme switch is in the account panel and nowhere else",
          'id="themetoggle"' not in src
          and 'data-theme-set="light"' in auth_ts
          and 'data-theme-set="dark"' in auth_ts,
          "the theme switch must be the account panel's two buttons only")
    check("the account theme buttons are wired to the page theme",
          "act === 'theme'" in auth_ts and "theme().apply(" in auth_ts,
          "a theme button that does nothing is worse than none")
    check("there is no clear button in the header",
          'id="clear"' not in src
          and 'id="chatclear"' in src
          and "getElementById('chatclear')" in src,
          "clear belongs inside the chat section, not the header")
    check("the account panel has no last-assessment block",
          "Last assessment" not in auth_ts and "ac-skill" not in auth_ts,
          "the last assessment was removed from the account section")
    check("the switch writes the choice where the head reads it",
          "fluentify.theme" in src
          and re.search(r"localStorage\.setItem\(KEY", src) is not None
          and re.search(r"getItem\('fluentify\.theme'\)", src) is not None,
          "a choice that is not persisted is a choice you re-make every launch")
    check("the theme is applied before the first paint",
          re.search(r"<script>\s*\n\s*\(\)\s*=>", src) is not None
          or "document.documentElement.dataset.theme" in src.split("<style>")[0],
          "the attribute has to be set in the head, or the boot screen paints "
          "light and then flips")
    check("the browser chrome follows the theme",
          re.search(r'name="theme-color"', src) is not None
          and re.search(r"META = \{light: '#", src) is not None,
          "the address bar keeps the light color in the dark theme")
    check("the certificate keeps its paper in both themes",
          re.search(r"--doc-paper:", block) is not None
          and re.search(r"--doc-paper: #fffdf6", root_src) is not None,
          "a certificate is printed; it cannot turn navy with the app")

    # ------------------------------------------------------------- player --
    # One bar under the header for everything that makes a sound. The failure
    # it exists to prevent is a six-minute clip that can only be halted by
    # finding the card it came from, where the only control was "pause" -
    # which is not stop, it leaves the position and the download behind.
    check("there is a player bar under the header",
          re.search(r"</header>\s*<div id=\"player\"", src) is not None,
          "it must sit above the chat and the panels, or a panel opened on "
          "top of it would hide the only way to stop the audio")
    for ident, label in (("pltoggle", "Pause"), ("plstop", "Stop")):
        check(f"the player has a {label.lower()} control with an accessible name",
              re.search(r'id="' + ident + r'"[^>]*aria-label="[^"]+"', src) is not None,
              "an unlabelled icon button is a control nobody can find")
    check("the player is hidden until something is playing",
          re.search(r'id="player"[^>]*\bhidden\b', src) is not None,
          "an empty bar sitting above the conversation is furniture")
    check("the player hides when hidden despite being flex",
          re.search(r"\.player\[hidden\]\s*\{\s*display:\s*none", src) is not None,
          "display:flex beats the hidden attribute, so the bar would never "
          "go away")
    check("the seek track is a labeled slider",
          re.search(r'id="plseek"[^>]*role="slider"', src) is not None
          and re.search(r'id="plseek"[^>]*aria-valuenow', src) is not None,
          "a progress bar you cannot operate by keyboard excludes people")
    # One Audio, reused. Per-card players are how two clips end up talking
    # over each other.
    check("there is exactly one audio element in the page",
          len(re.findall(r"new Audio\(\)", src)) == 1,
          f"{len(re.findall(r'new Audio()', src))} of them: two clips can "
          "then play at once, which is what per-card players always did")
    check("BBC cards delegate to the player",
          re.search(r"play\.onclick = \(\) => \{[\s\S]{0,400}?Player\.clip\(", src) is not None,
          "a card with its own audio has no bar to stop it from")
    check("a card that is already playing toggles rather than stops",
          re.search(r"Player\.currentSrc === ep\.audio\) \{ Player\.toggle\(\);", src) is not None,
          "the button reads Play while pressing it wound the audio up")
    # Both directions, or the card and the bar end up disagreeing.
    # Bounded to the handler itself. A {0,220} window reached past the pause
    # listener and found owner(false) in the ended handler, so deleting the
    # pause notify still passed.
    notify = lambda ev, flag: re.search(
        r"addEventListener\('" + ev + r"',[^{]*\{[^}]*clip\.owner\(" + flag + r"\)", src)
    check("the card is told about both play and pause",
          notify("play", "true") is not None and notify("pause", "false") is not None,
          "notified on play only, the card kept reading Pause while the bar "
          "read Resume - two controls, one truth, disagreeing")
    # Most of the page calls Speech.speak directly; without a hook the bar
    # would only ever know about clips it started itself.
    check("the player watches Speech rather than being called",
          re.search(r"Speech\.onchange = sync;", src) is not None
          and re.search(r"emit\(\) \{ if \(this\.onchange\) this\.onchange", src) is not None,
          "otherwise the bar sits blank while a word is being spoken")
    # The catch has to actually clear things. Only checking that a catch
    # existed passed with a catch that re-armed the broken state.
    caught = re.search(
        r"speechSynthesis\.speak\(u\);\s*\}\s*catch \(err\) \{(.*?)\n    \}", src, re.S)
    body = caught.group(1) if caught else ""
    check("a throwing speech engine cannot wedge the playing state",
          bool(caught) and "this.playing = null;" in body and "this.emit();" in body,
          "speak() throws synchronously on a bad utterance; unless the catch "
          "clears playing and emits, Speech.playing stays set for ever and "
          "every later press reads as a stop instead of a start")
    check("the speech scan collapses under prefers-reduced-motion",
          re.search(r"@media \(prefers-reduced-motion: reduce\)[\s\S]*?"
                    r"\.player\.speech \.pltrack i \{ animation: none", src) is not None,
          "a bar sweeping back and forth forever is what that setting is for")

    # ---------------------------------------------------------- bbc mirror --
    # The catalog listed 1123 episodes of which 5 could be played, which
    # reads as broken rather than as small. It now lists exactly what exists.
    cat = ROOT / "bbc_6min.json"
    if cat.exists():
        import json as _json
        doc = _json.loads(cat.read_text(encoding="utf-8"))
        eps = doc.get("episodes") or []
        mirrored = [e for e in eps if str(e.get("audio", "")).startswith(
            (doc.get("mirrored") or {}).get("public_base", "\x00"))]
        check("every listed episode is one that can actually be played",
              len(mirrored) == len(eps) and eps,
              f"{len(eps) - len(mirrored)} of {len(eps)} point at the BBC "
              "rather than the mirror; the list is meant to be what exists")
        check("the catalog count matches the episode list",
              doc.get("count") == len(eps),
              "the header number and the list have to agree")
        levels = {e.get("level") for e in eps if e.get("level")}
        check("a short catalog still spans more than one CEFR level",
              len(levels) >= 3 or len(eps) < 6,
              f"levels present: {sorted(levels)} - ten clips of one band is a "
              "worse listening course than three")

    # --------------------------------------------------------------- the mic --
    # It was a click handler and nothing else. On Android a long press raises
    # the text-selection callout and the browser suppresses the second click,
    # so dictation started and nothing ever stopped it.
    mic = fn_body(src, "mountMic")
    check("the mic is driven by pointer events, not click alone",
          "pointerdown" in mic and "pointerup" in mic,
          "a click is suppressed by the long-press callout on Android")
    check("a canceled press stops dictation",
          "pointercancel" in mic,
          "a gesture the system takes over ends the press without a click")
    check("the pointer is captured so a slide off the button still releases",
          "setPointerCapture" in mic,
          "people slide off a button without looking, and then it sticks")
    check("losing the capture is treated as the end of the press",
          "lostpointercapture" in mic,
          "otherwise a gesture taken over by the system leaves it listening")
    for cause, why in (("visibilitychange", "the page being hidden"),
                       ("pagehide", "the page being closed"),
                       ("blur", "the window losing focus")):
        check(f"dictation stops on {cause}",
              cause in mic,
              f"{why} leaves no way to stop it from the page")
    check("a stuck session is capped in length",
          "MAX_MS" in mic and "setTimeout(stop" in mic,
          "every escape route can still be missed by one path")
    check("the mic is told not to trigger the long-press callout",
          re.search(r"\.mic \{[^}]*touch-action:\s*none", src) is not None,
          "without touch-action the browser can steal the gesture")
    check("a recogniser that refuses to start is reported to the user",
          re.search(r"if \(!STT\.begin\(\)\)", mic) is not None,
          "begin() returns false on a denied permission; swallowing it leaves "
          "a button that does nothing")

    # ------------------------------------------------ language direction --
    # One rule for the whole page: a run of English is laid out left to right
    # wherever it sits, a run of Persian right to left. An English headline
    # inside a Persian card otherwise loses its full stop to the other end.
    check("English runs are laid out left to right and Persian runs right to left",
          '[lang="en"] { direction: ltr;' in src and
          '[lang="fa"], [dir="rtl"] { direction: rtl;' in src,
          "a per-block exception is how the direction drifts back")

    # ------------------------------------------------------- daily limit --
    # The token warning is one glass card in the middle of the chat now, not a
    # rail under the composer. It must be able to stand alone: laid over the
    # transcript, frosted, and hidden until it has something to say.
    lockui = fn_body(src, "lockUI")
    check("the composer still greys out at the limit",
          "box.classList.toggle('locked', full)" in lockui,
          "the block has to be visible, not just enforced")
    check("the token warning is a card in the chat, hidden until it is needed",
          re.search(r'<div id="tokcard" class="tokcard"[^>]*hidden', src) is not None,
          "a card that is always painted covers the transcript")
    tokcss = re.search(r"\n  \.tokcard \{(.*?)\n  \}", src, re.S)
    check("the token card is glass over the middle of the chat",
          tokcss is not None and "backdrop-filter: blur(" in tokcss.group(1)
          and "position: absolute" in tokcss.group(1)
          and "linear-gradient(" in tokcss.group(1),
          "the card needs to be frosted, centred and graded, not a tinted box")
    note = fn_body(src, "noteText")
    check("the card is written by noteText and leaves when it is silent",
          "getElementById('tokcard')" in note and "card.hidden = true" in note,
          "an empty card still covers the conversation")
    check("the last messages still offer the market",
          "prem-open-low" in note and "left <= 2" in note and "+ Open market" in note,
          "the one moment the note is useful is the one moment it must offer a way on")

    # ------------------------------------------------- scroll-to-latest --
    # It was at bottom:78px, which is inside the composer, so it floated over
    # the message input. Now anchored to the transcript, whose height is not a
    # constant to drift against.
    check("the transcript is wrapped so the jump button can anchor to it",
          '<div class="chatwrap">' in src and "</div>\n  <button id=\"jump\"" not in src,
          "positioning the button against the window is what put it on the composer")
    check("the jump button lives inside that wrapper",
          re.search(r'<div class="chatwrap">.*?<button id="jump".*?</div>', src, re.S)
          is not None)
    jumpcss = re.search(r"\n  \.jump \{(.*?)\n  \}", src, re.S)
    jb = jumpcss.group(1) if jumpcss else ""
    # The offset is only safe because the wrapper is the containing block:
    # 14px then means 14px above the last message whatever the chrome's
    # height, instead of 14px up from the app and on top of the composer.
    wrap = re.search(r"\n  \.chatwrap \{(.*?)\n  \}", src, re.S)
    check("the jump button is offset from the transcript, not from the window",
          wrap is not None and "position: relative" in wrap.group(1)
          and "position: absolute" in jb,
          "without a positioned wrapper, bottom: is measured from the app and "
          "lands on the composer again the moment the chrome changes height")
    check("the jump button is centered on the transcript",
          "left: 50%" in jb and "translateX(-50%)" in jb,
          "the reading column is centered here, so the button belongs there too")
    check("the press state keeps the centring",
          ".jump:active" in src and "translateX(-50%) scale(.93)" in src,
          "a bare scale() drops translateX(-50%) and the button lurches sideways")
    check("the jump button meets the touch target minimum",
          re.search(r"width: 44px", jb) is not None)
    # The unread badge on that button was redundant: the transcript already
    # says what arrived, and a gold count over a button whose only job is to
    # scroll answers a question nobody asked. The button stays; the counter
    # must not come back with it.
    check("the jump button carries no unread badge",
          'id="jumpn"' not in src and re.search(r"\bunread\b", src) is None,
          "the unread count the learner called redundant is back")
    check("no styling is left for the badge either",
          re.search(r"\n  \.jump b\s*[,{]", src) is None,
          "a rule for a badge that no longer exists")

    # "Listen to this message" is gone from every message: a speaker on every
    # answer turned the transcript into a player, and the Listening section is
    # where listening happens. The other two tools stay.
    check("messages carry no listen button",
          'Listen to this message' not in src and 'speakBtn' not in src,
          "a per-message speaker is back in the transcript")
    check("the speaker's glow style came out with it",
          'speakGlow' not in src and re.search(r"\n\s*\.mtool\.on\s*\{", src) is None,
          "an animation for a button that no longer exists")
    check("the transcript tools are wired without a speaker",
          'tools.append(copyBtn, againBtn)' in src and 'speakBtn' not in src,
          "the tools row still tries to append a removed button")

    # The suggestion row is gone. It was a fixed strip of eight canned
    # questions that never changed, it cost a whole band of the screen on a
    # phone, and everything it offered is already reachable from the panels
    # or by typing. The check is here so it cannot quietly come back with its
    # CSS and its click handler still attached to a missing element.
    check("there is no suggestion chip row",
          'id="chips"' not in src and "class=\"chip\"" not in src,
          "the hint row was removed; do not bring it back")
    check("nothing still looks for the removed chip row",
          "getElementById('chips')" not in src,
          "a listener bound to a missing element throws and takes the rest of "
          "the boot script with it")
    # .chip or .chips opening a rule, but not .cchip, which belongs to the
    # word panels and is still in use.
    orphan = re.findall(r"\n\s*\.chips?\s*[,{]", src)
    check("no orphaned .chip styling is left behind", not orphan,
          f"{len(orphan)} selector(s) for a row that no longer exists")

    # ------------------------------------------------------------ panels --
    # Every panel in the markup has to be in the CSS that hides it. #dpanel
    # was added to the markup without being added to the display:none rule, so
    # the Today panel simply sat in the flow: 2400px of cards on an 844px
    # phone, leaving #chat sixteen pixels tall. Nothing caught it, because
    # every check looked at the panels the CSS already mentioned.
    # The panels are the ones with a tile, in the order Panels.TILES lists
    # them: that table is what the top bar toggles, so a panel missing from the
    # CSS is a panel that is always on screen. #rpanel lays
    # themselves out with flex, so either display is accepted for the open
    # state; #emojipanel is a dialog with the hidden attribute and is not one
    # of these at all.
    tiles = re.search(r"const TILES = \{(.*?)\};", src, re.S)
    panels = sorted(set(re.findall(r"(\w+panel):\s*'", tiles.group(1)))) if tiles else []
    check("the panel table is where this check can read it", len(panels) >= 6,
          f"found {panels}")
    for btn in (re.findall(r"\w+panel:\s*'(\w+)'", tiles.group(1)) if tiles else []):
        check(f"the {btn} tile exists for its panel",
              f'id="{btn}"' in src,
              "Panel's TILES points at a tile that is not in the markup")

    # Comments count in a manual read and must not count here: the note above
    # this very rule names the two panels it had to be given, and scanning the
    # raw source found them in the comment and called the rule correct.
    css = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)

    def has_display(panel: str, kind: str) -> bool:
        for m in re.finditer(r"([^{}]*)\{\s*display:\s*(block|flex)", css):
            sel = m.group(1)
            if f"#{panel}.open" in sel and m.group(2) == kind:
                return True
        return False

    hidden = []
    for m in re.finditer(r"([^{}]*)\{\s*display:\s*none", css):
        hidden += re.findall(r"#(\w+panel)", m.group(1))
    missing = [p for p in panels if p not in hidden]
    check("every panel in the tile table is hidden until it is opened",
          not missing,
          f"{missing} would sit in the flow, eating the chat the way the "
          "Today panel did")
    unopenable = [p for p in panels
                  if not (has_display(p, "block") or has_display(p, "flex"))]
    check("every panel has an .open rule that shows it", not unopenable,
          f"{unopenable} could never open")

    # The section words are the other way into a panel, and the only one that
    # works without aiming at the top bar. Level and Account had no word at
    # all: every other section opened on its name and these two did not, which
    # read as two panels that were broken rather than two that were unlisted.
    # Each entry has to point at a panel and a tile that actually exist.
    table = re.search(r"const SECTIONS = \{(.*?)\n\};", src, re.S)
    check("the section table is where this check can read it",
          table is not None, "const SECTIONS is not in the page")
    if table:
        entries = re.findall(r"\n  (\w+): \{\s*\n?\s*panel: '(\w+)', btn: '(\w+)'",
                             table.group(1))
        check("every section entry parses", len(entries) >= 8, f"found {entries}")
        for name, panel, btn in entries:
            check(f"the {name} section points at a real panel and tile",
                  f'id="{panel}"' in src and f'id="{btn}"' in src,
                  f"{panel} / {btn} is not in the markup, so the section word "
                  "opens nothing")
        names = [e[0] for e in entries]
        for want in ("level", "account"):
            check(f'"{want}" is a section the chat can open',
                  want in names,
                  "it is a panel with a tile but no word, which is the state "
                  "this check exists to prevent")
    # The close button is the only way out of a panel, so its hit area is a
    # floor, not a style. The visible box has come down twice (44 -> 40 -> 32)
    # to leave the bilingual titles their width, which is fine only as long as
    # the target the thumb actually gets stays thumb-sized: after the last trim
    # that job belongs to the transparent overlay under the glyph.
    close = re.search(r"\n  \.pclose \{(.*?)\n  \}", src, re.S)
    size = re.search(r"width: (\d+)px", close.group(1)) if close else None
    chip = re.search(r"\n  \.pclose::before \{(.*?)\n  \}", src, re.S)
    inset = (re.search(r"inset: (\d+)px", chip.group(1)) if chip else None)
    box = int(size.group(1)) if size else 0
    visible = box - 2 * int(inset.group(1)) if inset else box
    check("the panel close button is still a thumb target", box >= 40,
          f"the button box is {box}px - a lucky tap, and it is the only way"
          " out of a panel")
    check("the panel close chip is small enough to stay in its corner",
          visible <= 32,
          f"the visible chip is {visible}px, which is the size the corner was"
          " asked to stop shouting at")

    # ------------------------------------------------------- review list --
    # The regression: opening the panel painted nothing.
    toggle = fn_body(src, "togglePanel")
    check("togglePanel exists", bool(toggle))
    check("togglePanel routes through the panel shell",
           "Panels.toggle" in toggle,
           "focus and aria-expanded must not diverge from the open class")
    # The hook used to run in togglePanel. It now lives in Panels.set(), which
    # is the only thing that opens a panel. Checking the old location would let
    # the exact regression this file was written for come back unnoticed.
    openbody = fn_body(src, "set")
    check("opening a panel runs its per-panel hook",
           "if (hook) hook();" in openbody,
           "generated panels must repaint on open")
    check("togglePanel passes the per-panel hook down",
           "PANEL_ON_OPEN" in toggle)

    hooks = re.search(r"PANEL_ON_OPEN\s*=\s*\{(.*?)\n\};", src, re.S)
    check("PANEL_ON_OPEN is declared", bool(hooks))
    hook_body = hooks.group(1) if hooks else ""
    check("the review panel is wired to repaint on open",
           "rpanel" in hook_body and "AdultsUI.review.open()" in hook_body,
           "the deck lives in the TypeScript app; opening it asks the app to repaint")

    # The deck itself moved to web/app/src/review: a store, a React panel and
    # the bridge the word cards call. These checks follow it there, because a
    # rule that only holds in the file nobody loads is not a rule. The intent is
    # unchanged - a saved word repaints the panel at once, an empty deck says
    # what to do, and painting a hidden panel is not paid for.
    deck_src = (ROOT / "web" / "app" / "src" / "review" / "deck.ts").read_text(encoding="utf-8")
    panel_src = (ROOT / "web" / "app" / "src" / "review" / "ReviewPanel.tsx").read_text(encoding="utf-8")
    check("the review deck is owned by the TypeScript app",
           obj_method(src, "Review", "add") == "" and "const Review = {" not in src,
           "a second Review object in the page would fight the app for the panel")
    check("Review.add repaints after saving",
           "this.changed();" in deck_src and "add(" in deck_src,
           "saving a word with the panel open must update it immediately")
    check("the deck's empty state says what to do",
           "No words saved yet" in panel_src,
           "an empty list must say what to do, not show nothing")
    check("the panel paints from one store",
           "useSyncExternalStore" in panel_src and "deck.subscribe" in panel_src,
           "two copies of the deck is how the toolbar and the cards diverge")
    check("the bridge installs window.Review for the word cards",
           "win as unknown as { Review: typeof compat }" in (ROOT / "web" / "app" / "src" / "review" / "mount.tsx").read_text(encoding="utf-8"))

    # ---------------------------------------------------------- mic button --
    check("the mic icon is an SVG, not an emoji",
           "btn.innerHTML = MIC_ICON" in src)
    check("mountMic is guarded against a double mount",
           "if (document.getElementById('mic')) return;" in src)
    check("the mic is never given the disabled attribute",
           re.search(r"(?<![A-Za-z_$])btn\.disabled", src) is None,
           "a disabled button does not fire click, so tapping it would be dead")

    # ------------------------------------------------------------- toasts --
    check("toast() is defined", "function toast(" in src)
    check("toast() has a host element", 'id="toasthost"' in src)

    # ------------------------------------------------------------- motion --
    check("the motion module is a single IIFE",
           src.count("const Motion = (() =>") == 1)
    check("motion is initialised on boot", "Motion.init();" in src)

    # ------------------------------------------------------- speech to text
    stt = fn_body(src, "STT") or src[src.index("const STT = {"):][:6000]
    check("STT picks an engine at runtime", "engine()" in src)
    check("STT falls back to the Android bridge",
           "window.AndroidSTT" in src)
    check("a recogniser that refuses to start is reported",
           "if (!STT.begin())" in src,
           "otherwise a denied permission is a button that does nothing")

    # --------------------------------------------------- the built bundle --
    if BUILT.exists():
        built = BUILT.read_text(encoding="utf-8")
        check("the built page carries the review on-open hook",
              "PANEL_ON_OPEN" in built)
        check("the built page carries the mic SVG", "MIC_ICON" in built)
        check("the built page carries toast()", "function toast(" in built)
        loaded = re.findall(r"loadJSON\('([^']+)'", built)
        check("the built page still loads every data file",
              len(loaded) >= 13, f"only {len(loaded)}: {loaded}")
        # The offline boot hands its data to the engine through a positional
        # destructure. Leaving one name in after its loadJSON() came out of
        # the Promise.all shifts every name after it by one - the engine then
        # builds with the wrong file and no suite notices, because bot.js is
        # only ever constructed correctly on the web side.
        i = built.find("Promise.all([")
        if i != -1:
            j = built.find(".then(([", i)
            k = built.find("]) => {", j)
            if j != -1 and k != -1:
                promises = re.findall(r"loadJSON\('([^']+)'\)",
                                      built[i:j])
                picked = [x.strip() for x in
                          built[j + len(".then((["):k].split(",") if x.strip()]
                check("the offline destructure matches its promise list, in order",
                      promises == picked,
                      f"{len(promises)} loads but {len(picked)} names; "
                      f"anything after the first divergence is off by one")

        # Every data file is read behind the loading screen, the two big ones
        # included. They used to be fetched on first use instead, on the
        # reasoning that a panel most people never open should not cost every
        # start-up 1.4 MB - which is true and also irrelevant, because the
        # screen is held for five seconds whatever the machine does. Deferring
        # them only moved the wait from start-up to the first tap, and made
        # the progress bar on the loading screen count three of seven.
        boot_block = built[i:j] if i != -1 else ""
        for name, why in (("bbc_6min", "the Listen tab's catalog"),
                          ("word_arch", "the Sentences panel's word chips")):
            check(f"{name}.json is loaded during the boot",
                  f"loadJSON('{name}')" in boot_block,
                  f"{why} should be read while the loading screen is up, not "
                  f"on the first tap")
        # ...and because the boot holds the screen, it has to reach the same
        # loadAllSections() the web build does. The offline page used to have
        # its own smaller boot that filled five panels and left two empty
        # until they were opened.
        check("the offline boot fills the panels through loadAllSections",
              re.search(r"return loadAllSections\(\);", built) is not None,
              "one boot, one place to look when a section comes back empty")
        check("the offline boot is dismissed through Boot, not a bare timer",
              "Boot.ready()" in built
              and "Boot.hide()" not in (built[j:] if i != -1 and j != -1 else ""),
              "Boot.hide() straight after the reads throws away the five "
              "second floor and the loading screen is a flicker")

        leftovers = sorted(set(re.findall(r"fetch\(\s*['\"]/api/[^'\"]+", built)))
        check("no server calls survive in the offline page", not leftovers,
              ", ".join(leftovers))
    else:
        check("the built page exists", False, "run build_apk_ui.py")

    # ------------------------------------------- a starter says what it sends --
    # The home chips send a query, and send() echoes that query back as the
    # learner's own message. So a chip reading "Simple present" must send
    # "simple present": it sent "present simple", which the lesson accepted as
    # a keyword - the reply was right and the sentence above it was inside out.
    block = ""
    starters = re.search(r"const STARTERS = \[(.*?)\];", src, re.S)
    if starters:
        block = starters.group(1)
    entries = re.findall(r"\[\s*'([^']+)'\s*,\s*'([^']+)'\s*,\s*'([^']+)'\s*\]", block)
    check("the home starter chips are declared", len(entries) >= 4,
          f"{len(entries)} chips found in STARTERS")
    sends = {label: query for query, label, _ in entries}
    check("the Simple present chip sends the words it shows",
          sends.get("Simple present") == "simple present",
          f"the chip shows 'Simple present' but sends {sends.get('Simple present')!r}")
    check("every starter query is written the way its chip is",
          all(q == q.lower() for q in sends.values()),
          f"a query is capitalised, so the echoed sentence is not what the chip says")
    grammar = ROOT / "grammar.json"
    if grammar.exists():
        try:
            topic = json.loads(grammar.read_text(encoding="utf-8"))["topics"]["simple_present"]
            words = [w.lower() for w in topic["keywords"]["en"]]
            check("the lesson still accepts both word orders",
                  "simple present" in words and "present simple" in words,
                  f"keywords are {words}, so one of the two spellings now misses")
            check("the lesson title is the wording the chip shows",
                  topic["title"]["en"].lower() == "simple present",
                  f"title is {topic['title']['en']!r}")
        except (KeyError, ValueError) as exc:
            check("grammar.json still carries the simple_present lesson", False, str(exc))
    if BUILT.exists():
        built = BUILT.read_text(encoding="utf-8")
        check("the offline build sends the corrected words too",
              "'simple present', 'Simple present'" in built,
              "the APK was not rebuilt after the starter changed")

    # ---- the grammar lesson, as the template lays it out -------------------
    # Grammar is TypeScript now, so these read its components and its store
    # under web/app/src/grammar rather than the page string - the same split
    # the Vocabulary checks above already make. The claims are unchanged:
    # six blocks in reading order, a drill that mixes its question shapes, a
    # recall check that books the next one at 1, 3, 7 and 21 days, and a
    # dashboard built from what the learner actually answered. Each is checked
    # here because each is the thing the lesson is for: a lesson that only
    # reads well but never comes back is a page, not a course.
    lesson = grammar_panel[grammar_panel.index("function LessonView("):]
    lesson = lesson[:lesson.index("function BlankQuestion(")]
    order = [lesson.find('title="' + label + '"') for label in
             ("In context", "The pattern", "Persian contrast", "Common mistakes", "Practice")]
    check("the lesson is the template's six blocks, in its order",
          all(i >= 0 for i in order) and order == sorted(order),
          f"found at {order}: a learner reads the rule before the example otherwise")
    check("the reference is folded away inside the In context part only",
          'className="gref vnode"' in lesson
          and lesson.index('title="In context"') < lesson.index('className="gref vnode"')
          < lesson.index('title="The pattern"'),
          "the full chapter stays in the scene page, not on every part of the lesson")
    check("How it is built reads in Persian, then the English example under it",
          "gref-fat2" in lesson and ".gref-fat2" in src
          and 'className="gref-fat2" dir="rtl" lang="fa"><Bi' in lesson
          and 'className="gref-en gref-ex" dir="ltr" lang="en"' in lesson
          and ".gref-ex {\n    direction: ltr" in src
          and lesson.index("gref-fat2") < lesson.index("gref-ex")
          and "<bdi" in grammar_panel,
          "Persian first, the English sentence on its own left-to-right line, "
          "and a Latin run inside the Persian kept as one left-to-right island")
    check("the reference is numbered stops, forms first",
          "gref-step" in lesson and "gref-n" in grammar_panel
          and 0 < lesson.find("The forms") < lesson.find("How it is built")
          < lesson.find("When to use it") < lesson.find("Examples")
          < lesson.find("Remember"),
          "the chapter has to read in an order, not as four lists in one fold")
    check("the pattern is one line of formula",
          "gpat-f" in lesson and "topic.structure || [])[0]" in lesson,
          "the formula is the first structure row, not the whole table again")
    check("the pattern page keeps English left to right and Persian right to left",
          "gpat-f\" dir=\"ltr\"" in lesson and "gpat-ff" in lesson
          and ".gpat-ff" in src and "direction: rtl" in src
          and ".gpat-nf2" in src and ".gpat-lab" in src
          and 'className="gpat-lab" dir="ltr" lang="en"' in lesson
          and 'className="gpat-en2" dir="ltr" lang="en"' in lesson,
          "the form is named, its formula is left to right, and the Persian "
          "reading sits apart from the English tip")
    check("the context, contrast and mistakes pages keep the same directions",
          "gctx-scene\" dir=\"ltr\"" in lesson and "gctx-s\" dir=\"ltr\"" in lesson
          and "gwarn-f2\" dir=\"rtl\"" in lesson and "gpair-yf2\" dir=\"rtl\"" in lesson
          and ".gwarn-f2" in src and ".gpair-yf2" in src and "gpair-ok\" dir=\"ltr\"" in lesson
          and "gmis-w\" dir=\"ltr\"" in lesson and "gmis-a\" dir=\"ltr\"" in lesson
          and "gpair-yf2" in lesson and ".gpair-yf2" in src
          and ".gctx-f" in src and ".gwarn-f" in src and ".gmis-yf" in src
          and "gref-en\" dir=\"ltr\"" in lesson and ".gref-en" in src
          and ".gref-formf" not in src and ".gref-rows" not in src,
          "the why lines mixed English and Persian in one paragraph")

    # the pages themselves, not only the order of them: a lesson whose
    # "In context" is three bare sentences and whose pattern page shows only
    # the affirmative is a summary, and the build asked for the pages.
    check("the lesson opens on a scene, named as one",
          "gctx-scene" in lesson and "topic.scene" in lesson,
          "a page of example sentences is not a situation")
    check("the pattern page shows no form the reference already taught",
          "gpat-f" in lesson and "topic.structure || [])[0]" in lesson
          and "slice(1)" not in lesson and "gform-e" not in lesson
          and "gpat-nf2" in lesson and ".gpat-nf2" in src,
          "the folded reference already lists every form; the pattern page "
          "repeating them was the duplication the brief names")
    check("the contrast page prints the failing translation beside the working one",
          "gpair-x" in lesson and "gpair-ok" in lesson and "contrast.pairs" in lesson,
          "a warning with no example of the failure is advice, not a lesson")
    check("every mistake on the page carries its error type",
          "gmis-tag" in lesson and "m.tag" in lesson,
          "the dashboard's weekly line has to name something the page said")
    check("the practice page is the drill, not a description of it",
          "gprev" not in lesson and "SHAPES" not in lesson,
          "five labelled rows above the button repeated what the questions "
          "themselves say")

    # the shelf's header search is the page's static field now (#gsearch in
    # #gpanel), adopted into the header row like Vocabulary's: without it the
    # header row hides itself and the shelf loses its magnifier too.
    check("the shelf search is page markup the header row adopts",
          'id="gsearch"' in src and 'class="psearch"' in src
          and "FluentifyGrammarSearch" in src
          and "پ.searchField ?? searchField" not in (src + grammar_mount)
          and "searchPort.ensure()" in grammar_mount
          and "book.setSearch(searchField.value)" in grammar_mount
          and 'id="gsearch"' not in grammar_panel,
          "a search drawn inside the React root is never adopted by the header "
          "row, so the magnifier hides itself over the shelf")
    check("the shelf search filters from the store and says its count",
          "book.shown(t)" in grammar_panel and "SearchCount" in grammar_panel
          and "gpanelcount" in grammar_search
          and "نمایش همه" in grammar_search
          and "چیزی پیدا نشد" in grammar_search
          and "PanelSearch.attachAll" not in src.split("gpanel: () => {")[1].split("},")[0],
          "a filter that never painted its count, or a second box beside it, "
          "leaves the shelf looking unsearched when it is not")
    check("the search field leaves with the lesson and returns with the words",
          "route.kind === 'shelf'" in grammar_mount
          and "hideShelf" in (grammar_panel + grammar_mount)
          and "book.setSearch(searchField.value)" in grammar_mount,
          "the magnifier must not sit over a drill, and the typed words are "
          "kept when the learner comes back to the shelf")

    drill = grammar_store[grammar_store.index("  items(topic: GrammarTopic"):]
    drill = drill[:drill.index("  /* ---- the recall schedule")]
    for kind in ("gap", "choose", "fix", "translate", "order"):
        check(f"the drill mixes a '{kind}' item",
              "'" + kind + "'" in drill,
              "five gaps test one skill five times")

    check("the practice set is eight items, all five shapes",
          "pool.length < 8" in drill
          and drill.count("add(") >= 8
          and "'gap'" in drill and "'choose'" in drill and "'translate'" in drill
          and "'fix'" in drill and "'order'" in drill,
          "five items of the same kind is a taster, not a practice")
    check("every attempt draws its own order, never two shapes in a row",
          "shuffleShapes(pool)" in drill
          and "item.kind !== last" in grammar_store
          and "legal[Math.floor(Math.random() * legal.length)]" in grammar_store,
          "a fixed sequence turns a repeat visit into the same test twice")

    # a word-order item is assembled from a bank of buttons, not typed into a
    # field: on a phone, typing the sentence is the very skill the item is not
    # testing
    quick = grammar_panel[grammar_panel.index("function DrillView("):]
    quick = quick[:quick.index("function ResultView(")]
    check("a word-order item is built by tapping, not typed",
          "gorder" in quick and 'className="gchip word placed"' in quick
          and "setPicked((p) => p.filter((_, x) => x !== at))" in quick
          and "setPicked((p) => [...p, k])" in quick,
          "the words have to be clicked into place, and clicked back out")
    check("the order item has no text field to type into",
          "q.kind === 'order' && (q.chips || []).length" in quick
          and 'className="ginput"' in quick,
          "one branch or the other: a bank of chips, or a field")

    srs = grammar_store[grammar_store.index("export const STEPS"):]
    srs = srs[:srs.index("  /* One miss, one tag")]
    check("the review intervals are 1, 3, 7 and 21 days",
          "export const STEPS = [1, 3, 7, 21]" in srs,
          "the schedule the template asks for, in one place")
    check("a miss restarts the schedule instead of advancing it",
          "rec.step = 0" in srs and "rec.lapses" in srs,
          "an interval that survives a wrong answer is not spaced review")
    check("a clean check books the next interval",
          "rec.step = Math.min(STEPS.length, (rec.step || 0) + 1)" in srs,
          "correct answers move the lesson forward one step")

    dash = grammar_panel[grammar_panel.index("function DashboardCard("):]
    dash = dash[:dash.index("function RefFormCard(")]
    for needle, what in (
            ("first attempt", "first-attempt accuracy"),
            ("held at 7 days", "day-7 retention"),
            ("held at 21 days", "day-21 retention"),
            ("per lesson", "time to complete"),
            ("You have missed ", "the weak-point line")):
        check(f"the dashboard reports {what}", needle in dash,
              "a number nobody can act on is decoration")
    check("the dashboard's weak points come from the error tags",
          "book.noteMiss(q.tag)" in grammar_panel and "s.tags[tag]" in grammar_store,
          "counted by error type, not by lesson failed")
    check("a child's panel never draws the adult dashboard",
          "book.isKids()" in dash and "ports.isKids()" in grammar_store,
          "the adult shelf and the child's are different screens")

    # ---- the vocabulary examples, as their own page ----------------------
    # A word page used to end with whatever sentences the dictionary kept for
    # it, which for most words was nothing. The examples are now a page of
    # their own inside the entry, drawn from vocab_examples.json - and the
    # page is TypeScript, so these checks read the component, not the template.
    check("the vocabulary examples are read from their own file",
          "once<ExamplesDoc>('vocab_examples', () => examplesOnceGen)" in vocab_ports
          and "readExamples()" in vocab_reader,
          "two megabytes of sentences are read when a word's page opens, not "
          "at boot, and the APK carries the same file as data/vocab_examples.json")
    word_page = vocab_reader[vocab_reader.index("export function WordPage"):
                            vocab_reader.index("export function ExamplesPage")]
    check("the word entry links to its examples page instead of inlining them",
          "book.openExamples(dom, pair, from)" in word_page
          and "examples.slice(0, 5)" not in word_page,
          "a tail of sentences under the meanings is what made an entry look "
          "finished with its examples still below the fold")
    ex_page = vocab_reader[vocab_reader.index("export function ExamplesPage"):]
    check("the examples page heads the word with its sound and its Persian",
          "vex-hero" in ex_page and "record?.ipa" in ex_page
          and "vh-fa" in ex_page and "vex-band" in ex_page,
          "a learner has to know which word, which band and what it means "
          "before reading six sentences built around it")
    marker = vocab_reader[vocab_reader.index("function Marked("):
                          vocab_reader.index("export function ExamplesPage")]
    check("every example marks the word inside its sentence",
          "<Marked text={example.en} marks={record?.marks} />" in ex_page
          and 'className="vex-mark"' in marker and "record?.marks" in ex_page,
          "the word is what the sentence is an example of; without the mark "
          "the learner has to find it in the line themselves")
    check("every example is the sentence with its Persian line under it",
          "example.fa" in ex_page and "vex-fa fa" in ex_page,
          "the data gives every example a meaning, so the card draws it "
          "without asking first: a card without its Persian is the one thing "
          "this page must never show")
    check("the bands are filters on the examples page",
          "vex-chip" in ex_page and "setBand(level)" in ex_page,
          "level-centred means a learner can read only their own band")
    check("the examples page has a way back to its word",
          "book.setRoute({ kind: 'word', dom, pair, from })" in ex_page,
          "a page inside the entry with no way back traps the reader in it")
    # The footer pager over the vocabulary body ('< Contents >' with its
    # previous/next arrows) is gone: Vocabulary is a React root now and the
    # book frame must not adopt it. The header back chip stays, so the
    # All/Collection pages still return to the contents page.
    vocab_tabs = (ROOT / "web" / "app" / "src" / "vocab" / "Tabs.tsx").read_text(encoding="utf-8")
    check("the progress block is right to left",
          '<div className="vlprog" dir="rtl" lang="fa">' in vocab_tabs,
          "the progress block follows the Persian structure: right to left")
    check("vocabulary has no book footer pager any more",
          "vbody:" not in reading_book and "levelName" not in reading_book,
          "the < Contents > footer with its arrows was redundant and stays removed")
    check("the vocabulary book frame and its dead styles are gone",
          "vbody:" not in reading_book and "#vpanel.bk-on" not in src
          and ".bkpins .vbar" not in src and ".vlback" not in src,
          "no code of the removed footer survives in the frame or the page")
    check("the APK carries the examples file",
          (ROOT / "android/app/src/main/assets/www/data/vocab_examples.json").exists(),
          "without the copy the Examples page is empty in the offline app")

    # ---- the pager's paint, cleared before the next one -------------------
    # Opening a lesson, turning its pages and coming back left the shelf
    # blank: the level box is a page of its own inside the lesson, so the
    # 'bk-away' the last paint put on it survived the shelf's return and hid
    # every band painted inside it. rebuild() clears the old paint before it
    # reads the new chapters, and this is that line.
    pager = reading_book[reading_book.index("  function rebuild() {"):]
    pager = pager[:pager.index("  /* The reader's place belongs to the reader")]
    cleared = pager.find("classList.remove('bk-away')")
    read = pager.find("chapters = chaptersOf(flow);")
    check("the pager clears its last paint before reading the next chapters",
          cleared >= 0 and read >= 0 and cleared < read,
          "a stale 'bk-away' on a wrapper hides the page painted inside it, "
          "which is how Back to Grammar came up empty")

    # ---- the plan card and the sign-in gate ------------------------------
    # The plan is the only thing on the page that paints above everything else,
    # and the gate is the door. A card shown while the gate was up covered the
    # form a learner has to fill in before the app will let them in at all.
    home_src = (ROOT / "web" / "app" / "src" / "home" / "Home.ts").read_text(encoding="utf-8")
    gate = fn_body(home_src, "gateUp")
    check("the page can tell when the sign-in gate is up",
          "getElementById('auth')" in gate and "hidden" in gate,
          "without that the plan has no way to know the door is open")
    for name in ("maybePlan", "showPlan"):
        check(f"{name}() refuses to paint over the sign-in gate",
              "if (gateUp()) return;" in fn_body(home_src, name),
              "the card would cover the login form again")
    check("the gate moves a plan that is already on screen",
          "ports.home()?.behindGate?.(true)" in auth_ts and "ports.home()?.behindGate?.(false)" in auth_ts,
          "a session that runs out mid-page still leaves the card on top")
    # The gate is opened from Auth.init, before Home's declaration is reached,
    # so the bare name is in its dead zone: it threw and the page never booted.
    check("the auth flow reaches Home through window, never the bare name",
          not re.search(r"typeof Home !== 'undefined' \&\& Home\.behindGate", auth_ts)
          and "home: () => window.Home" in src
          and "ports.home()?.behindGate" in auth_ts,
          "reading a later const before it is initialised throws instead of "
          "saying undefined")

    # ----------------------------------------------------------------------
    if FAILURES:
        print(f"FAIL  {len(FAILURES)} of {CHECKS} UI checks\n")
        for f in FAILURES:
            print(f"  {f}")
        return 1
    print(f"PASS  all {CHECKS} UI checks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
