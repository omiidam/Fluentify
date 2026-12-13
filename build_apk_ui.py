#!/usr/bin/env python3
"""Generates the offline Android UI (assets/www/index.html) from webapp.py.

The Python preview talks to /api/chat, /api/grammar and /api/vocabulary. The
APK has no server, so those calls are rewritten to use the bundled bot.js
engine and the JSON files in assets/www/data. The Sentence panel fetches
nothing: it is five journey cards built from the bundled journeys.json.
Keeping one source of truth means the desktop preview and the app never drift.
"""

import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).parent
OUT = ROOT / "android/app/src/main/assets/www/index.html"
DATA = OUT.parent / "data"

# Every file the offline boot Promise.all() asks for. If one is missing the
# whole bundle fails to start with "could not load the language data", which
# is a blank app and a confusing error - so the list is declared here, once,
# next to the code that fetches them, and checked on every build.
BUNDLED_DATA = [
    "memory.json", "glossary.json", "grammar.json", "phrases.json",
    "jokes.json", "listening.json",
    "word_arch.json",
    "distinctions.json", "idioms.json", "corrections.json",
    "stt.json", "bbc_6min.json", "register.json", "foxes.json",
    "daily.json", "slang.json",
    # Adult Listen: the join table between daily.json conversations and
    # phrases.json topics, with their images and display labels. No dialogue
    # and no audio is duplicated in it.
    "listen_map.json",
]

# Files a panel fetches the first time it is opened, not at boot. The library
# reads books.json when the Books panel opens, so a copy here is what makes
# lesson words available offline without costing every start-up the read.
LAZY_DATA = [
    # Word Quest: the rack of letters and the answer keys for every puzzle,
    # read the first time a child opens the game
    "wordquest.json",
    "books.json",
    # the Reading panel's strategies, passage and answer keys: read when the
    # panel opens, like the library
    "reading.json",
    # the support around each passage: purpose, background question, key words,
    # the Persian gloss map and the inference flags. Read with the passages
    "reading_loop.json",
    # Mini stories: the story, its Persian and its answer keys, read when the
    # panel opens
    "stories.json",
    # The one-time level check: banded questions, marked in the page
    "level_test.json",
    # Word partners for the practice sheet: read when a drill is opened, not at
    # boot, and only about 40 KB
    "collocations.json",
    # The learning path: the seven level spaces, the A1 course and its
    # examination. Read when the section opens, never at boot
    "path.json",
    # The kids bank: words, mini lessons, stories, reading, listening and
    # phrases. Only a kids account reads it, and only when the page needs it
    "kids.json",
    # Hero Quest: ranks, missions and the answer keys of the challenges that
    # are not drawn from kids.json. Read when the game opens
    "heroquest.json",
    # Travel English: eighteen situations, their sentences, words, dialogues
    # and patterns. Read when the travel card is opened, never at boot
    "travel.json", "journeys.json",
    # Every taught word's meanings, read the first time a word is opened for
    # its other senses and never at boot
    "senses.json",
    # Every vocabulary word's example sentences, at least two each: read the
    # first time a word's Examples page is opened, never at boot
    "vocab_examples.json",
    # The word-knowledge base: family, collocations, patterns, register,
    # mistakes and the Persian Bridge traps, merged by build_vocab_use.py.
    # Read when the Vocabulary panel opens, never at boot
    "vocab_use.json",
    # The composer's spell dictionary: affix rules, word list and the app's
    # own taught words. 971 KB, and read only when the field is first touched,
    # so it costs nothing at boot and nothing to a learner who never types.
    "spell.json",
]

src = (ROOT / "webapp.py").read_text(encoding="utf-8")
html = re.search(r'HTML_TEMPLATE = r"""(.*?)"""', src, re.S).group(1)

def sub(text: str, old: str, new: str, what: str,
        count: int = -1, required: bool = True) -> str:
    """html.replace, but it refuses to fail quietly.

    str.replace returns the input unchanged when the pattern is absent and
    raises nothing, so an edit to webapp.py that moves one of these anchors
    silently ships an APK with that piece missing. It happened: dropping a
    boot call made the data-loading rewrite a no-op and the offline app shipped
    with no engine, no data and no panels, while the build still passed.
    """
    if old not in text:
        if required:
            sys.exit(
                f"build_apk_ui: cannot rewrite {what}\n"
                f"  the offline build and webapp.py have drifted apart - the "
                f"pattern this step replaces no longer exists in the page.\n"
                f"  expected to find: {old[:110]!r}"
            )
        return text
    return text.replace(old, new, count)


# the offline build has the config file in its own data/ folder, so the marker
# becomes a plain fetch-free assignment filled from that file at boot
html = sub(html, "/*__STT_CONFIG__*/", "", "the STT config marker")

# The APK talks to the same central service when a build supplies its address.
# Without one the cloud layer is present but disabled, so an offline install
# behaves exactly as before instead of waiting on an address that cannot exist.
API_BASE = os.environ.get("FLUENTIFY_API_BASE", "").rstrip("/")
try:
    APP_VERSION = (ROOT / "android" / "version.properties").read_text(encoding="utf-8")
    APP_VERSION = re.search(r"versionName=([0-9.]+)", APP_VERSION).group(1)
except (OSError, AttributeError):
    APP_VERSION = "1.0.0"
cloud_cfg = {
    "enabled": bool(API_BASE),
    "apiBase": API_BASE,
    "version": APP_VERSION,
    "platform": "android",
    "environment": os.environ.get("FLUENTIFY_ENV", "development"),
    "graceDays": int(os.environ.get("FLUENTIFY_OFFLINE_GRACE_DAYS", "14")),
}
html = sub(html, "/*__CLOUD_CONFIG__*/",
           "window.CLOUD_CONFIG = " + json.dumps(cloud_cfg) + ";",
           "the cloud config marker")
html = sub(html, "/*__CLOUD_JS__*/",
           (ROOT / "web" / "cloud" / "cloud.js").read_text(encoding="utf-8"),
           "the cloud client")

# The boot screen is TypeScript: web/boot/boot.ts is the source and
# tools/build_boot.py compiles it to web/boot/boot.js, which is what both the
# page and the APK inline. Required, not optional: a template whose marker
# survives has no loader at all, and a loader inlined from a missing file is
# the overlay that never comes down.
BOOT_DIR = ROOT / "web" / "boot"
for path, marker, what in (
        # The adult dashboard and the Chat view are their own source files, like
        # the cloud client and the boot screen: the page and the APK inline the
        # exact files that were reviewed, not a copy that can drift.
        # Home's three scripts moved into the Adults bundle
        # (web/app/src/home/); its stylesheet still ships as a file.
        (ROOT / "web" / "home.css", "/*__HOME_CSS__*/", "the Home stylesheet"),
        # The Adults TypeScript app: one bundle holding React and every panel
        # that has moved into web/app/src. Missing here means an APK whose
        # Review panel never paints, so it is required like the rest.
        (ROOT / "web" / "app" / "adults.js", "/*__ADULTS_UI__*/",
         "the Adults app bundle"),
        (BOOT_DIR / "boot.js", "/*__BOOT__*/", "the boot module"),
        (BOOT_DIR / "boot.css", "/*__BOOT_CSS__*/", "the boot stylesheet"),
        (BOOT_DIR / "boot.html", "<!--__BOOT_MARKUP__-->", "the boot markup")):
    if not path.exists():
        sys.exit(f"build_apk_ui: {path.relative_to(ROOT)} is missing - "
                 f"run tools/build_boot.py")
    html = sub(html, marker, path.read_text(encoding="utf-8"), what)

# No language model ships in the APK. A correction model is hundreds of
# megabytes of weights and an inference runtime, and the offline page is
# JavaScript: the rule engine in bot.js is the only checker the app has, and
# that is checked here rather than assumed.
_stray = [p.relative_to(ROOT) for p in
          (ROOT / "android/app/src/main/assets/www").rglob("*")
          if p.suffix in (".onnx", ".safetensors", ".wasm") or p.name == "pytorch_model.bin"]
if _stray:
    sys.exit(f"build_apk_ui: model weights are in the offline bundle: {_stray[:3]}")

# 1) send(): call the local engine instead of the HTTP endpoint
#
# Matched structurally rather than as an exact copy of the web body, which
# used to break the build on any edit to the catch block in webapp.py while
# leaving the offline copy silently out of date.
m = re.search(r"(  showTyping\(\);\n  try \{\n)(.*?)(\n  \} catch \(e\) \{\n)(.*?)(\n  \}\n)", html, re.S)
if not m:
    sys.exit("could not find the send() try/catch in the template")

engine = """    await sleep(160);                       // a beat so the typing dots show
    // the dictionary is 335 shards, so only the ones this message can touch
    // are read - and they are read before respond(), which is synchronous
    await bot.loadLexiconFor(text);
    // the words the library does not hold come from a free dictionary, and
    // that is a fetch - so it is asked here, before respond(), like the shards
    await bot.loadWordApiFor(text);
    const reply = bot.respond(text);
    hideTyping();
    // the same kids wrapper the online page uses, so the offline tutor is
    // friendly in exactly the same way
    add(Kids.says(text, reply), 'bot');
    // finishing a practice unlocks that topic's exam — refresh the panel so
    // the 🎓 button stops showing the lock
    if (/exam is now open|آزمون باز شد/i.test(reply) &&
        document.getElementById('gpanel').classList.contains('open') &&
        typeof window.loadGrammar === 'function') {
      window.loadGrammar();
    }"""

# The offline app has no server to lose, so it reports the engine's own error
# rather than "is the server running". Everything else about the failure path
# is identical to the web build on purpose: nothing is charged, and the words
# go back in the box.
failure = """    hideTyping();
    // Nothing was taught, so nothing should have been charged. The seed is
    // added before the request to keep the meter moving while it is in flight;
    // a message that never produced a reply must not cost one of the day's
    // messages.
    Seed.add(-1);

    // The composer was already cleared, so the words are gone from the screen
    // unless we put them back.
    input.value = text;
    add('⚠️ Something went wrong — ' + e.message +
        `\\nYour message is back in the box, and none of your ${SEED_GOAL} ` +
        'daily messages was used.\\nپیام شما به کادر برگشت و از سهم امروز کم نشد.',
        'bot', {err: true});"""

html = html[:m.start()] + m.group(1) + engine + m.group(3) + failure + m.group(5) + html[m.end():]

# 2) the panels: read from the bundled JSON instead of the API. The Sentences
#    panel fetches nothing any more - it is five journey cards built from the
#    bundled journeys.json - so there is no fetch there to rewrite.
#    Grammar is TypeScript now and reads its shelf through the page's loadJSON
#    door (the grammar port's topics()), so the data-loader rewrite below
#    serves it too; there is no fetch left to rewrite here.
# The Vocabulary panel is TypeScript and reads its domains through
# loadJSON('vocabulary'), which the data-loader rewrite below already points at
# data/vocabulary.json. There is no fetch left in the panel to rewrite.
# every occurrence, not just the first: loadWordArch has a second call site
html = sub(
    html,
    """    const r = await fetch('/api/wordarch');
    const bands = await r.json();""",
    """    const bands = await wordArchBands();""",
    "loadWordArch's fetch")
# bbcDoc() is the cached reader, not a loader of its own: the fetch lives on
# one line and loadBBC() only awaits it. Rewritten where it actually is.
html = sub(
    html,
    """  bbcDocCache ||= fetch('/api/bbc').then((r) => r.json());""",
    """  bbcDocCache ||= bbcCatalogue();""",
    "bbcDoc's fetch")

# StudyPlan.refine() asks the server planner once per assessment on the web.
# In the APK there is no server, so the whole call becomes a rejection and
# refine() takes its usual quiet fall-back to the local engine's plan. The
# bundle is minified and the variable names change per build, so this matches
# the call by its fixed text at both ends, and refuses to pass if it is gone.
html, n_refine = re.subn(
    r'fetch\("/api/v1/study-plan".*?credentials:"same-origin"\}\)',
    'Promise.reject(new Error("offline"))', html, count=1)
if n_refine != 1:
    raise SystemExit("build_apk_ui: cannot rewrite the study-plan refine call - "
                     "the pattern is gone from the bundle")

# The level check submits its sitting the same way: the local result is
# already stored, so the offline call is rejected and the sitting stays on
# the device, which the submit treats as "offline" and quietly keeps.
html, n_sitting = re.subn(
    r'fetch\("/api/v1/intelligence/assessment/sitting".*?credentials:"same-origin",body:JSON\.stringify\(.*?\}\)\}\)',
    'Promise.reject(new Error("offline"))', html, count=1)
if n_sitting != 1:
    raise SystemExit("build_apk_ui: cannot rewrite the level sitting submit - "
                     "the pattern is gone from the bundle")


# The Object.assign below the rewritten fetch is left alone on purpose: it is
# what fills the offline cache.

# 2b) the emoji picker's data loader: data/*.json instead of /api/emojis
#
# The web build has no data/ directory, so it reads a file by name over the
# API; the offline page has the directory and no server.
html = sub(
    html,
    """const _json = {};
const loadJSON = (name) => (_json[name] ||= (async () => {
  /* A verified content package, if one has been downloaded, is the copy to
     read. It only ever contains fully hash-checked files, and the bundled or
     server copy remains the fallback. */
  try {
    if (window.Cloud && Cloud.enabled && Cloud.content) {
      const cached = await Cloud.content.cached(name);
      if (cached) return cached;
    }
  } catch (e) { /* fall through to the normal source */ }
  const r = await fetch('/api/' + name);
  if (!r.ok) throw new Error(name + ' could not be read (HTTP ' + r.status + ')');
  return r.json();
})());""",
    """const _json = {};
const loadJSON = (name) => (_json[name] ||= (async () => {
  /* A downloaded, hash-checked package wins over the bundled copy; the
     bundle is complete, so an unavailable cache still boots the app. */
  try {
    if (window.Cloud && Cloud.enabled && Cloud.content) {
      const cached = await Cloud.content.cached(name);
      if (cached) return cached;
    }
  } catch (e) { /* use the bundled file */ }
  const r = await fetch('data/' + name + '.json');
  if (!r.ok) throw new Error(name + '.json could not be read (HTTP ' + r.status + ')');
  return r.json();
})());""",
    "the data loader")

# 3) boot: read every bundled file, build the engine, then fill the panels
#
# The web build boots on one line - loadAllSections(), behind a loading screen
# that is held for five seconds whatever the machine does. The offline page
# boots on the same call: the only difference is where the sections' contents
# come from. They are not fetched from /api/* any more (the rewrites above), so
# the data has to come out of assets/www/data and the engine has to be built
# from it before loadAllSections() has anything to draw.
#
# The anchor is that one boot line, matched in webapp.py and not in any of the
# text the rewrites above produce. An anchor built out of rewritten text is an
# anchor that vanishes the day a rewrite changes shape, and this build has
# already shipped once because an earlier anchor stopped matching.
_offline_boot = "loadAllSections().finally(() => Boot.ready());"

_offline_block = r"""/* offline boot: read every bundled file, build the engine, and then run the
   web build's own loadAllSections() behind the loading screen.

   Every file is read here, including bbc_6min.json and word_arch.json. They
   used to be deferred to the first tap on Listen or Sentences, which was a
   sensible idea before the loading screen existed and is a pointless one now:
   the screen is held for five seconds regardless, so reading 1.4 MB behind it
   costs the user nothing and saves the first tap a stall. It also means the
   progress bar counts real reads rather than idling at one number. */
let bot = null, grammarTopics, phraseTopics, vocabGroups, listeningLevels;
/* Filled by the boot below, read by the two helpers the panel loaders call.
   Plain values rather than promises: by the time a loader can reach them the
   files are already in hand, and a promise here would only invite a load
   before the boot has finished handing them over. */
let _bbc = null, _bands = null;
const bbcCatalogue = () => _bbc;
const wordArchBands = () => _bands;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
/* loadJSON, _json and the emoji picker's cache live in the page script above,
   rewritten in step 2b to read data/*.json. Declaring them again here would be
   two top-level consts of the same name in one script - a SyntaxError that
   takes the whole page down. */

/* The eleven files the engine is built from, then the four that only fill the
   UI. Every name here is the name of the file it came from, and the same
   names, in the same order, are destructured on the other side of the .then.
   That is not a style preference: tools/check_ui.py compares the two lists,
   because a dropped name in the destructure shifts every name after it by one
   and the engine then builds out of the wrong files without saying so. */
Promise.all([loadJSON('memory'), loadJSON('glossary'), loadJSON('grammar'),
             loadJSON('phrases'), loadJSON('jokes'), loadJSON('listening'),
             loadJSON('distinctions'), loadJSON('idioms'),
             loadJSON('corrections'), loadJSON('stt'), loadJSON('register'),
             loadJSON('foxes'), loadJSON('bbc_6min'), loadJSON('word_arch'),
             loadJSON('daily'), loadJSON('slang'), loadJSON('vocab_use'),
             loadJSON('listen_map')])
  .then(([memory, glossary, grammar, phrases, jokes, listening,
          distinctions, idioms, corrections, stt, register, foxes, bbc_6min,
          word_arch, daily, slang, vocab_use, listen_map]) => {
    // every file the engine can read must be handed to it, or a section
    // silently comes back empty offline
    bot = new Fluentify({memory, glossary, grammar, phrases, jokes, listening,
                         distinctions, idioms, corrections, register,
                         daily, slang});

    // The Listen panel's catalog, links only: no transcript is ever served.
    _bbc = bbc_6min;

    // The Sentences panel's word chips, banded by level. Built here rather
    // than on first open so that open is a repaint and nothing else.
    _bands = (() => {
      const bands = {};
      Object.entries(word_arch.words).forEach(([, e]) => {
        (bands[e.level || 'A1'] = bands[e.level || 'A1'] || [])
          .push({en: e.en, fa: e.fa, pos: e.pos, forms: e.forms,
                 level: e.level, domains: e.domains || []});
      });
      Object.values(bands).forEach((v) => v.sort((a, b) => (a.en < b.en ? -1 : 1)));
      return bands;
    })();

    listeningLevels = listening.levels.map((lv) => ({
      id: lv.id, title_en: lv.title.en, title_fa: lv.title.fa,
      blurb_en: lv.blurb.en, blurb_fa: lv.blurb.fa, sentences: lv.sentences,
    }));
    // Use the engine's own unwrapped maps so panel data always matches the
    // structures bot.js actually uses.
    grammarTopics = Object.entries(bot.grammar).map(([id, t]) => ({
      id, title_en: t.title.en, title_fa: t.title.fa, level: t.level || '',
      query_en: t.keywords.en[0],
      practice_en: t.keywords.en[0] + ' exercises',
      exam_en: t.keywords.en[0] + ' exam',
      practice_n: (t.practice || []).length,
      exam_n: (t.exam || []).length,
      structure: t.structure || [], explain: t.explain || [],
      function: t.function || [], examples: t.examples || [],
      tip: t.tip || {}, practice: t.practice || [], exam: t.exam || [],
      gid: t.gid || '', context: t.context || [], contrast: t.contrast || {},
      mistakes: t.mistakes || [], minutes: t.minutes || 3,
      /* the scene the lesson opens on, and the pairs the contrast page
         prints: authored per lesson, so the pages have something to say */
      scene: t.scene || null,
    }));
    /* The full shelf and its free gate (first two per level open), the same
       rule the server applies in gate_grammar. Locked lessons keep their
       card and lose their body here, at build time, so nothing downstream
       has to re-derive it. */
    window.__offlineGrammarFullAll = grammarTopics;
    window.__offlineGrammarFull = (() => {
      const seen = {};
      return grammarTopics.map((tp) => {
        const lv = tp.level || '';
        seen[lv] = (seen[lv] || 0) + 1;
        if (seen[lv] <= 2) return tp;
        return { ...tp, locked: true, structure: [], explain: [],
                 function: [], examples: [], practice: [], exam: [],
                 context: [], mistakes: [], tip: {}, contrast: {},
                 scene: null };
      });
    })();
    grammarTopics = window.__offlineGrammarFull;
    phraseTopics = Object.values(bot.phrases).map((t) => ({
      title_en: t.title.en, title_fa: t.title.fa, level: t.level || 'A1',
      query: t.keywords.en[0], count: t.phrases.length,
    }));
    vocabGroups = bot.glossaryGroups.map((g) => ({
      en: g.en, fa: g.fa,
      items: g.domains.map((id) => {
        const d = bot.glossary[id];
        return {
          id, title_en: d.list_label.en, title_fa: d.list_label.fa,
          level: d.level || 'A1',
          query_en: d.keywords.en[0], query_fa: d.keywords.fa[0],
          count: d.words.length, words: d.words,
        };
      }),
    }));

    /* The Vocabulary panel reads this grouped list instead of /api/vocabulary:
       the APK has the glossary, not the server route. A free reader keeps
       every card and opens only the domains that are in the first two of
       every Collection they sit in (the server overlap rule). The full
       list and word book stay on window.Fluentify*Full so a premium or
       kids reload serves the whole shelf without a re-read. */
    window.FluentifyOfflineVocabFull = vocabGroups;
    window.FluentifyOfflineUseFull = vocab_use || null;
    (() => {
      try {
        var cols = (vocab_use && vocab_use.collections) || [];
        var hits = {};
        for (var ci = 0; ci < cols.length; ci++) {
          var doms = cols[ci].domains || [];
          for (var di = 0; di < doms.length; di++) {
            var ok = di < 2;
            hits[doms[di]] = (hits[doms[di]] === undefined ? ok : (hits[doms[di]] && ok));
          }
        }
        var openDom = {};
        Object.keys(hits).forEach(function(k) { if (hits[k]) openDom[k] = true; });
        window.__offlineOpenDoms = openDom;
        var openWords = {};
        for (var gi = 0; gi < vocabGroups.length; gi++) {
          var items = (vocabGroups[gi] || {}).items || [];
          for (var ii = 0; ii < items.length; ii++) {
            var item = items[ii];
            if (openDom[item.id]) {
              for (var wi = 0; wi < (item.words || []).length; wi++) {
                openWords[String(item.words[wi][0] || "").toLowerCase()] = true;
              }
            } else {
              item.locked = true;
              item.words = [];
            }
          }
        }
        window.__offlineOpenWords = openWords;
      } catch (e) { /* the offline shelf keeps its cards and loses its words */ }
    })();
    window.FluentifyOfflineVocab = vocabGroups;

    /* Listen and BBC, offline: the same first-two rule as the server. The
       page reads these two sets (window.__offlineListenOpen / __offlineBbcLocked)
       when it loads the catalogs, so the offline app and the web app lock the
       same talks and the same episodes. */
    window.__offlineBbcLocked = true;
    window.__offlineListenFull = null;
    try {
      var lm = listen_map || {};
      var topicIds = Object.keys(bot.phrases || {});
      var placed = {};
      (lm.conversations || []).forEach(function(r) {
        if (r && r.id && r.topic) (placed[r.topic] = placed[r.topic] || []).push(r.id);
      });
      var order = [];
      topicIds.forEach(function(tt) {
        (placed[tt] || []).forEach(function(id) { if (order.indexOf(id) < 0) order.push(id); });
      });
      (lm.conversations || []).forEach(function(r) {
        if (r && r.id && order.indexOf(r.id) < 0) order.push(r.id);
      });
      var open = {};
      order.slice(0, 2).forEach(function(id) { open[id] = true; });
      window.__offlineListenOpen = open;
      window.__offlineListenFull = order;
    } catch (e) { /* offline shelf keeps its cards */ }


    // speech-to-text settings, straight from the same stt.json the CLI reads.
    // STT.cfg is read once, when STT is declared - which is above this block -
    // so setting window.STT_CONFIG alone would leave the offline app reading
    // an empty config and falling back to the browser's defaults.
    window.STT_CONFIG = stt;
    STT.cfg = stt;

    /* Every section, now, while the loading screen is up. The web build does
       exactly this and the offline build used to do its own smaller version
       of it: one boot, one place to look when a section comes back empty. */
    return loadAllSections();
  })
  .then(() => Boot.ready())
  .catch((e) => {
    add('⚠️ could not load the language data: ' + e.message, 'bot', {err: true});
    // The screen still has to come down. A caught rejection is not an
    // unhandled one, so nothing else will dismiss it, and the ceiling timer
    // is twenty seconds away.
    Boot.ready();
  });"""
html = sub(html, _offline_boot, _offline_block, "the offline boot block")

# Nothing else is needed to make the page tail work: it no longer calls the
# panel loaders itself, because loadAllSections() does and the offline page
# reuses that same call.

# 4) load bot.js before the page script
assert "\n<script>\n" in html
# bot.js gets a content hash. Without one the browser keeps serving the
# previous engine after a rebuild, and the offline app silently runs old
# behavior against new data - which is exactly how the register feature
# looked absent on the offline bundle when the file on disk plainly had it.
_bot_file = ROOT / "android/app/src/main/assets/www/bot.js"
_bot_sha = hashlib.sha1(_bot_file.read_bytes()).hexdigest()[:8] \
    if _bot_file.exists() else "dev"
html = sub(html, "\n<script>\n",
           f'\n<script src="bot.js?v={_bot_sha}"></script>\n<script>\n',
           "the inline script tag", 1)

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(html, encoding="utf-8")
print("wrote", OUT, len(html), "chars")

# The spell checker itself: the same 10 KB nspell bundle the web build serves
# at /spell.js, next to the page so a relative <script src> finds it through
# the asset loader.
shutil.copyfile(ROOT / "spell" / "nspell.js", OUT.parent / "spell.js")
print("copied the spell checker ->", OUT.parent / "spell.js")

# ---------------------------------------------------------------------------
# sync the data files
# ---------------------------------------------------------------------------
DATA.mkdir(parents=True, exist_ok=True)
missing = []
for name in BUNDLED_DATA + LAZY_DATA:
    src = ROOT / name
    dest = DATA / name
    if not src.exists():
        missing.append(name)
        continue
    shutil.copyfile(src, dest)
print(f"synced {len(BUNDLED_DATA) + len(LAZY_DATA) - len(missing)}"
      f"/{len(BUNDLED_DATA) + len(LAZY_DATA)} data files -> {DATA}")
if missing:
    for name in missing:
        print(f"  ! {name} is missing from the repository root")
    print("  the APK will fail to start until these exist "
          "(tools/fetch_bbc_6min.py builds bbc_6min.json)")
    raise SystemExit(1)

# ---------------------------------------------------------------------------
# sync the dictionary
# ---------------------------------------------------------------------------
# The dictionary ships as shards under data/lex/, next to the other data files,
# because that is where the engine's loader looks: it asks for one shard per
# word of the current message and caches what it read, so the app never parses
# 12 MB at boot and a lookup costs one small file. Every shard is copied - a
# missing one is not a crash, it is a word that silently has no meaning.
LEX_SRC = ROOT / "lexicon"
LEX_DEST = DATA / "lex"
shards = sorted(LEX_SRC.glob("*.json")) if LEX_SRC.exists() else []
if not shards:
    raise SystemExit("build_apk_ui: lexicon/ is empty - run tools/build_lexicon.py")
LEX_DEST.mkdir(parents=True, exist_ok=True)
for stale in LEX_DEST.glob("*.json"):
    stale.unlink()
for shard in shards:
    shutil.copyfile(shard, LEX_DEST / shard.name)
print(f"synced {len(shards)} dictionary shards "
      f"({sum(s.stat().st_size for s in shards) / (1024*1024):.1f} MB) -> {LEX_DEST}")



# the offline page must not reference a server endpoint
leftovers = re.findall(r"fetch\(\s*['\"](/api/[^'\"]+)", html)
if leftovers:
    raise SystemExit("offline page still calls the server: " + ", ".join(set(leftovers)))

# ---------------------------------------------------------------------------
# parse the page before shipping it
# ---------------------------------------------------------------------------
# sync the two faces the page is set in. They live next to index.html so the
# relative url() in @font-face resolves over file:// as well as over http, and
# the offline app keeps the theme's typography instead of falling back to
# whatever the phone happens to ship.
FONT_DIR = ROOT / "fonts"
# The two licenses travel with the files: both faces are SIL OFL, and the
# terms require the license to ship wherever the font is redistributed.
FONTS = ["inter-latin.woff2", "vazirmatn.woff2",
         "OFL-inter.txt", "OFL-vazirmatn.txt"]
missing_fonts = [f for f in FONTS if not (FONT_DIR / f).exists()]
if missing_fonts:
    raise SystemExit("build_apk_ui: fonts missing from fonts/: "
                     + ", ".join(missing_fonts))
font_out = OUT.parent / "fonts"
font_out.mkdir(parents=True, exist_ok=True)
for name in FONTS:
    shutil.copyfile(FONT_DIR / name, font_out / name)
print(f"synced {len(FONTS)} font files -> {font_out}")

# ---------------------------------------------------------------------------
# the mascot
# ---------------------------------------------------------------------------
# The boot screen, the header and every message row draw brand/fox-*.png. They
# have to travel with the page for the same reason the fonts do: relative urls,
# no server. Both are produced from one source by tools/build_brand.py, so this
# only copies - a missing file is a build failure, not a mascot that quietly
# turns into a broken image inside the app.
BRAND_DIR = ROOT / "brand"
# kids-fox-bg.png is the watermarked scene under every kids page: the page's
# own cream veil sits over it at 89%, so the art reads at about 11%. It has to
# travel with the page for the same reason the mascot does - inside the APK the
# background would otherwise be a 404 and the page would fall back to flat cream.
# kids-fox.svg and kids-fox-face.svg are the children's mascot, exported from
# the one drawing in webapp.py by tools/build_kids_fox.py: the whole fox for
# the loading screen, the face for the header and every reply. They are swapped
# in by CSS inside body.kids, so inside the APK they must exist at the same
# relative path or the kids page would fall back to the adult logo.
BRAND_FILES = ["fox-mark.png", "fox-face.png", "kids-fox-bg.png", "kids-fox.png",
               "kids-fox-face.png", "kids-fox.svg", "kids-fox-face.svg",
               # One photograph per adult journey card. The card draws it
               # at 58px, so the file is 256px - sharp on a 3x phone and
               # about 20 KB, which is what keeps four of them cheap in
               # the APK.
               "journey-food.jpg", "journey-makeup.jpg",
               "journey-travel.jpg", "journey-sports.jpg",
               "journey-tech.jpg", "journey-entertainment.jpg",
               "journey-social.jpg", "journey-nature.jpg",
               "journey-fashion.jpg",
               "journey-health.jpg", "journey-home.jpg", "journey-work.jpg",
               "journey-money.jpg",
               # The signatory's own hand, re-inked from the scan so the
               # certificate prints the strokes, not a script font.
               "signature.png"]
missing_brand = [f for f in BRAND_FILES if not (BRAND_DIR / f).exists()]
if missing_brand:
    raise SystemExit("build_apk_ui: brand art missing from brand/: "
                     + ", ".join(missing_brand)
                     + " - run: python3 tools/build_brand.py")
brand_out = OUT.parent / "brand"
brand_out.mkdir(parents=True, exist_ok=True)
for name in BRAND_FILES:
    shutil.copyfile(BRAND_DIR / name, brand_out / name)
# A file that is no longer listed must leave the APK as well: a copy left
# behind by an earlier build is 100 KB nobody draws and nobody notices.
for stale in sorted(brand_out.iterdir()):
    if stale.is_file() and stale.name not in BRAND_FILES:
        stale.unlink()
print(f"synced {len(BRAND_FILES)} brand files -> {brand_out}")

# Every section's banner photograph (brand/hero/<section>.jpg). The page names
# them from its own map, so the whole folder is copied: a new section banner
# cannot be forgotten here, and an unwritten one shows as a hole nobody wants
# in an offline build.
HERO_DIR = BRAND_DIR / "hero"
hero_out = brand_out / "hero"
if not HERO_DIR.exists():
    raise SystemExit("build_apk_ui: brand/hero/ is missing - the section "
                     "banners have nowhere to travel from")
hero_out.mkdir(parents=True, exist_ok=True)
hero_names = sorted(p.name for p in HERO_DIR.glob("*.jpg"))
for name in hero_names:
    shutil.copyfile(HERO_DIR / name, hero_out / name)
for stale in sorted(hero_out.iterdir()):
    if stale.is_file() and stale.name not in hero_names:
        stale.unlink()
print(f"synced {len(hero_names)} section banners -> {hero_out}")

# Adult Listen: the hero, one photograph per topic and one per conversation.
# The map, not this script, names the paths - every image it points at has to
# be inside the APK at the same relative path, or the section would show a
# hole where a scene should be. The whole folder is copied so a new topic
# picture cannot be forgotten here.
listen_map = json.loads((ROOT / "listen_map.json").read_text(encoding="utf-8"))
listen_images = sorted({
    image for image in [
        (listen_map.get("hero") or {}).get("image"),
        *[t.get("image") for t in listen_map.get("topics") or []],
        *[c.get("image") for c in listen_map.get("conversations") or []],
    ] if image
})
missing_listen = [p for p in listen_images if not (ROOT / p).exists()]
if missing_listen:
    raise SystemExit("build_apk_ui: Listen images missing: " + ", ".join(missing_listen))
listen_out = brand_out / "listen"
listen_out.mkdir(parents=True, exist_ok=True)
for rel in listen_images:
    shutil.copyfile(ROOT / rel, listen_out / Path(rel).name)
print(f"synced {len(listen_images)} Listen images -> {listen_out}")

# Every file the page names under brand/ has to be inside the APK at that same
# relative path: a missing image is not an error the browser reports, so it is
# made an error here.
brand_asked = set()
if OUT.exists():
    # Only the forms a browser actually loads: a stylesheet url() or an
    # <img src>. A path in a comment is prose, not a request.
    brand_asked.update(re.findall(
        r"(?:url\(\s*['\"]?|src=[\"'])brand/([A-Za-z0-9_.-]+\.[A-Za-z0-9]+)",
        OUT.read_text(encoding="utf-8")))
missing_assets = sorted(n for n in brand_asked if not (brand_out / n).exists())
if missing_assets:
    raise SystemExit("build_apk_ui: the page names brand art the APK does not "
                     "carry: " + ", ".join(missing_assets)
                     + " - add it to BRAND_FILES")
print(f"checked {len(brand_asked)} brand paths the page names -> all inside the APK")

# The words panel teaches every kid word with a photograph of the thing it
# names. Those live in kids/words/<word>.jpg and are served from /kids/ over
# http - inside the APK there is no server, so the folder has to be copied in
# beside the page at the same relative path, or every card would show a broken
# image and a child would learn the word without the thing.
#   kids/words/<word>.jpg          the word cards
#   kids/reading/<passage>-<n>.jpg one photograph per page of a reading book
# Two folders, one rule: a picture the page asks for has to exist inside the
# APK at the same relative path, or the phone shows a hole where the thing
# was.
kids_synced = 0
for folder, missing in (("words", "python3 tools/fetch_kids_word_images.py"),
                        ("reading", "python3 tools/fetch_reading_images.py")):
    src = ROOT / "kids" / folder
    out = OUT.parent / "kids" / folder
    photos = sorted(src.glob("*.jpg")) if src.exists() else []
    if not photos:
        raise SystemExit(f"build_apk_ui: kids/{folder} is empty - run: {missing}")
    out.mkdir(parents=True, exist_ok=True)
    for shot in photos:
        shutil.copyfile(shot, out / shot.name)
    kids_synced += len(photos)
    print(f"synced {len(photos)} {folder} pictures -> {out}")

# ---------------------------------------------------------------------------
# the offline grammar engine
# ---------------------------------------------------------------------------
# The page analyses a sentence with a tagger that has to be in the APK: there
# is no server inside the app and no network to fetch one from. It sits in
# nlp/ next to index.html, and the WebView serves everything under
# assets/www through WebViewAssetLoader, so the page's relative url resolves
# inside the app exactly as it does over http. That is what makes the web
# build and the APK run the same file rather than two copies of it - and it
# needs no change to the WebView's settings or permissions.
NLP_FILE = ROOT / "nlp" / "fluentify-nlp.js"
if not NLP_FILE.exists():
    raise SystemExit("build_apk_ui: nlp/fluentify-nlp.js is missing - "
                     "run: cd nlp && npm install && npm run build")
nlp_out = OUT.parent / "nlp"
nlp_out.mkdir(parents=True, exist_ok=True)
shutil.copyfile(NLP_FILE, nlp_out / NLP_FILE.name)
# The MIT notices travel with the model: they are embedded in the bundle's
# first lines as well, and this is the readable copy for whoever opens the APK.
notices = ROOT / "nlp" / "THIRD-PARTY-NOTICES.md"
if notices.exists():
    shutil.copyfile(notices, nlp_out / "THIRD-PARTY-NOTICES.md")
print(f"synced the grammar engine ({NLP_FILE.stat().st_size / (1024*1024):.2f} MB) -> {nlp_out}")

# ---------------------------------------------------------------------------
# A duplicate top-level declaration between the page and bot.js - a `function
# esc` beside bot.js's `const esc` - is a SyntaxError that kills the entire
# inline script. The result is a silently blank app: nothing renders, nothing
# logs, and the APK builds fine. Chrome simply refuses to run the file.
#
# This exact bug shipped once, and only a real browser caught it, because the
# web build does not load bot.js and so never hit it. So the build parses the
# page now, with node, and refuses to produce an APK that cannot start.
import shutil
import subprocess

# The *last* script block, not the first: the head carries a small pre-paint
# block (the theme, read before the stylesheet resolves) and a greedy first
# match swallowed the whole document between the two.
blocks = re.findall(r"<script>\n(.*?)\n</script>", html, re.S)
if not blocks:
    raise SystemExit("could not find the page script to parse")
script = re.match(r"(?s)(.*)", blocks[-1])
# Both scripts share one global scope, so the collision only appears when
# they are checked together - which is exactly why checking the page on its
# own would have missed this.
bot_src = OUT.parent / "bot.js"
combined = ""
if bot_src.exists():
    combined += bot_src.read_text(encoding="utf-8") + "\n;"
combined += script.group(1)
check = ROOT / "tools/.cache/apk_page_check.js"
check.parent.mkdir(parents=True, exist_ok=True)
check.write_text(combined, encoding="utf-8")
if shutil.which("node"):
    parsed = subprocess.run(["node", "--check", str(check)],
                            capture_output=True, text=True)
    if parsed.returncode != 0:
        print(parsed.stderr[:2000])
        raise SystemExit(
            "the generated page is not valid JavaScript - refusing to ship an "
            "APK that cannot start. Watch for a top-level name declared twice "
            "across the page and bot.js."
        )
    print("page parses clean (node --check)")
else:
    print("node not found - skipped the page parse check")
