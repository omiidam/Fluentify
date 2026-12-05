# Fluentify Adults: the Python-to-TypeScript migration

This is the audit and the migration record for moving the **Adults interface**
out of the Python page and into TypeScript. It is written from the source, not
from the README, and it states what is migrated today as plainly as what is not.

---

## 1. What the existing architecture actually is

There is **no UI framework** in this project. Not Streamlit, not Flask with
Jinja, not NiceGUI, not Reflex, not Flet. The entire Adults interface is one
Python string.

| Fact | Where |
|---|---|
| The server is a stdlib `BaseHTTPRequestHandler` — one `Handler` class, no framework | `webapp.py`, last class in the file |
| The whole page is one raw string: `HTML_TEMPLATE = r"""…"""` | `webapp.py` |
| That string holds **≈16.9k lines of CSS**, **≈570 lines of markup**, **≈33k lines of JavaScript** | template |
| `render_page()` fills nine markers in the string at request time | `webapp.py` |
| There is no `package.json` at the project root, no bundler, no `node_modules` for the app | repo |
| The APK is one generated HTML file with everything inlined | `build_apk_ui.py` → `android/app/src/main/assets/www/index.html` |
| Python suite: 124 tests; static UI suite: `tools/check_ui.py`, 458 checks | `tests/`, `tools/` |

The page is served whole: 2.49 MB of HTML/CSS/JS before this migration, plus
~1 MB of JSON catalogs fetched by relative path, plus a 3.5 MB grammar model
loaded on first use. There is no router, no hydration, no component tree. Panels
are `<div>`s that a CSS class opens.

### Existing TypeScript, and why it matters

TypeScript is not new here, and neither is the pattern:

| Module | Source | Built to | Build script |
|---|---|---|---|
| Loading screen | `web/boot/boot.ts`, `web/boot/shell.ts` | `web/boot/boot.js/.css/.html` | `tools/build_boot.py` (bun) |
| Cloud/API client | `web/cloud/cloud.js` | inlined as-is | — |
| Home dashboard | `web/home.js`, `web/home.css` | inlined as-is | — |
| Study plan | `web/study_plan.js` | inlined as-is | — |

So the migration follows a pattern the project already chose: **author in
`web/`, compile with bun, inline the built file into the page at a marker, commit
the build.** The APK and the web page run the same bytes.

### Backend (stays Python)

`server/` — `api.py` (routes), `auth.py`, `db.py`, `sync.py`, `security.py`,
`admin.py`, `appdata.py`, and `server/intelligence/` (assessment engine,
assessment sessions, study plan + its DeepSeek adapter, prompts, budget,
provider, knowledge base, usage, security). API contract: `docs/backend/openapi.yaml`.

Page-level endpoints used by the Adults UI:

| Endpoint | Used by |
|---|---|
| `POST /api/chat` | the chat transcript |
| `GET /api/grammar` | Grammar panel |
| `GET /api/vocabulary` | Vocabulary panel |
| `GET /api/wordarch` | word cards, review lookup |
| `GET /api/bbc` | Listening (BBC 6 Minute catalog) |
| `POST /api/v1/study-plan` | Home study-plan card |
| `/api/v1/*` (openapi) | accounts, sync, subscription, app config |

---

## 2. Adults feature inventory

Every module lives in the page script unless a file is named. Line numbers are
of the page script as extracted from the template.

| Section | Module | Lines | Data | Storage |
|---|---|---|---|---|
| Chat | `add`, `renderText`, `renderGrammarLesson`, `ChatFox`, `Spell`, `Stickers`, `Seed` | ~1.0k–2.6k | `POST /api/chat`, `foxes.json`, `spell.json` | `fluentify.seed.*` |
| Home | `web/home.js` (1,257 lines) | — | level result, mastery, path, daily | several |
| Home study plan | `web/study_plan.js` (425 lines) | — | assessment result + `POST /api/v1/study-plan` | `fluentify.plan.*` |
| Vocabulary | `Vocab`, `VocabProgress`, `VocabLearn`, `showWord` | 5.6k–8.0k | `glossary.json`, `word_arch.json`, `senses.json`, `vocab_use.json`, `vocab_examples.json` | `fluentify.vocab.*` |
| Reading | `Reading` | 8.0k–9.4k | `reading.json`, `reading_loop.json` | `fluentify.reading.*` |
| Books | `Books`, `Book` | 9.4k–9.9k | `books.json` | — |
| Mini stories | `Stories` | 9.9k–10.7k | `stories.json` | — |
| Level check | `Level` | 10.7k–12.4k | `level_test.json`, assessment engine | result record |
| Learning path | `Path`, `PathModel` | 23.7k–25.1k | `path.json` | `fluentify.path.v1` |
| Grammar | `Grammar` | 26.0k–27.1k | `GET /api/grammar`, `grammar.json` | — |
| Sentences | `Journey` | 14.8k–16.2k | `journeys.json` | `fluentify.journey.v1`, `.fav.v1` |
| Listening / BBC | `Listen`, `Player` | 2.1k–5.4k | `listening.json`, `bbc_6min.json`, `GET /api/bbc` | — |
| Pronunciation | `Pronunciation`, `Speech`, `STT` | 1.9k–4.7k | `phonetics.json`, `pronunciation.json` | `fluentify.pron.*` |
| Writing | `Essay`, `WeeklyQuiz` | 21.0k–21.8k | inline rubric | — |
| Practice drills | `Practice`, `PracticeDrawer`, `Drills`, `Slip` | 22.2k–23.6k | `collocations.json`, `register.json`, `corrections.json` | error log |
| Review | **`web/app/src/review/`** | migrated | `fluentify.review` | `fluentify.review`, `fluentify.mastery.v1` |
| Progress / ledger | `Mastery`, `ErrorLog` | 21.8k–22.2k | derived | `fluentify.mastery.v1` |
| Daily | `Daily`, `DailyStore` | 20.9k–21.0k, 25.1k | `daily.json` | ticks |
| Account | `Auth` | 12.6k–14.0k | device-local account, `cloud.js` | `fluentify.auth.*` |
| Subscription | `Cloud`, account panel | `web/cloud/cloud.js` | `/api/v1/me/subscription` | — |
| Travel English | `Travel` | 14.2k–14.8k | `travel.json` | — |
| Certificate | `Cert` | 20.5k | result record | — |
| Sentence analyser | `NLP` | 28.1k | bundled `nlp/fluentify-nlp.js` (3.5 MB, on demand) | — |
| Panels / navigation | `Panels`, `PanelSearch`, `togglePanel`, `SECTIONS` | 2.6k, 2.9k, 20.7k, 28.0k | — | — |
| Theme | `Theme` | 12.4k | — | `fluentify.theme` |
| Kids | `Kids`, `KAnim`, `Cheer` | 16.2k–20.5k | `kids.json`, `wordquest.json`, `heroquest.json` | kids keys |

Kids has its own layer (`body.kids`) and is **out of scope** for this migration.

---

## 3. Migration matrix

| Panel | Old owner | New owner (target) | Status |
|---|---|---|---|
| Review (`rpanel`) | page `Review` object | `web/app/src/review/` (store + React panel) | **migrated** |
| Home (`hpanel`) | `web/home.js` | `web/app/src/home/` | next (already plain JS, not Python) |
| Study plan | `web/study_plan.js` | `web/app/src/plan/` | next |
| Vocabulary | page `Vocab*` | `web/app/src/vocab/` | pending |
| Grammar | page `Grammar` | `web/app/src/grammar/` | pending |
| Sentences | page `Journey` | `web/app/src/sentences/` | pending |
| Listening | page `Listen`/`Player` | `web/app/src/listening/` | pending |
| Reading | page `Reading` | `web/app/src/reading/` | pending |
| Books | page `Books` | `web/app/src/books/` | pending |
| Stories | page `Stories` | `web/app/src/stories/` | pending |
| Level check | page `Level` | `web/app/src/level/` | pending |
| Learning path | page `Path` | `web/app/src/path/` | pending |
| Practice | page `Practice*` | `web/app/src/practice/` | pending |
| Account | page `Auth` | `web/app/src/account/` | pending |
| Pronunciation | page `Pronunciation` | `web/app/src/sounds/` | pending |
| Daily / weekly quiz | page `Daily`, `WeeklyQuiz` | `web/app/src/daily/` | pending |
| Analyser | page `NLP` | `web/app/src/analyser/` | pending |
| Certificate | page `Cert` | `web/app/src/certificate/` | pending |
| Navigation shell | page `Panels` | `web/app/src/shell/` | pending |

No route is drawn by both: a panel's owner is whichever side renders it, and the
page's hook for a migrated panel calls the app.

---

## 4. Stack decision

| Concern | Choice | Why |
|---|---|---|
| Language | TypeScript 5.9, `strict`, `noUncheckedIndexedAccess`, `noUnusedLocals`, no `any`, no `@ts-ignore` (asserted by a test) | the point of the migration |
| UI | React 19.3 + `react-dom/client` | component reuse, one store per panel, no innerHTML |
| Bundler | **bun build** (`--format=iife --minify`), not Vite | the page and the APK inline their JavaScript; there is no module server to fetch chunks from, and `build_apk_ui.py` already inlines built files. Vite's dev server and chunk graph would need a second distribution path for the APK. |
| Styling | the page's existing CSS variables and class names | keeps the design system; no CSS-in-JS, no second palette |
| Routing | the existing panel model (`Panels`, `data-panel`) | there are no URLs per section; adding a router would change behaviour |
| Server state | none added yet | the panels read local JSON; TanStack Query would be used when a panel's data moves to the API |
| Validation | hand-written at the boundary (store `clean()`, response envelope) | no Zod yet: nothing in this stage parses an untrusted API response |
| Tests | `bun test` (store) + `unittest` (seam, page, builds) | one command per side, no new framework |
| Component/E2E | not added yet | next stage, with the harness |

### Bundle cost, measured

| | |
|---|---|
| `web/app/adults.js` (React + app, minified) | **227.7 KB** raw, **≈69 KB** gzip |
| Page before this change | ≈2,493 KB |
| Page after | 2,721 KB (+9.1%) |

That +228 KB is the one-time price of React for **all** migrated panels; each
section after this adds components, not another copy of React.

---

## 5. The migration harness

| Piece | What it does |
|---|---|
| `tools/build_app.py` | compiles `web/app/src/main.tsx` → `web/app/adults.js` (IIFE, minified, production React), refuses to ship a bundle that does not install `AdultsUI`, escapes literal `</script`, runs `node --check` |
| Marker `/*__ADULTS_UI__*/` | `webapp.py` inlines the bundle there for the web page; `build_apk_ui.py` inlines it for the APK |
| `window.FluentifyPorts` | the page hands its own modules (`Mastery`, `Speech`) to the app **explicitly** — a top-level `const` is a lexical binding, not a `window` property, and a bundle that reads `window.Mastery` finds nothing |
| `window.Review` | the bridge: `add/remove/toggle/has/items` for the word cards and the chat commands, backed by the TypeScript store |
| Ownership | one writer per panel. `PANEL_ON_OPEN.rpanel` asks the app to repaint; the page's old `Review` object is **removed**, not left disabled |
| Rollback | the bundle is the only implementation of the panel; reverting is `git revert` of one commit (there is no half-state to fall back into) |
| Tests | `tests/test_review_ui.py`: no second `Review` object, bundle present and inlined in both builds, no suppressed types, bun suite and `tsc` run from Python, the rendered page carries the app and no stale marker |

### Bugs found during the audit (fixed by the migration)

1. **The Review panel's Due tab never worked.** `paint()` called
   `this.paintDue(body)`, which was never written — the tab threw
   `this.paintDue is not a function`. The React panel implements it against the
   same ledger.
2. **The ledger was silently unreachable from a `window` lookup.** Fixed by
   `FluentifyPorts` (above).
3. `Review.reset()` and `Review.clear()` both reset the cursor but only one
   saved; the store now saves on both.

---

## 6. What is verified today

Measured on the running page (`python3 webapp.py`, Chromium via the preview):

| Check | Result |
|---|---|
| Panel renders saved words from `fluentify.review` | 3 words, `1/3 mastered · 33%` |
| Cards tab: reveal → grade → cursor moves | pass (`borrow` → `subtle`) |
| Grade writes the ladder | `saved:borrow` iv 0 → 1, due 2026-12-05 → 2026-12-06 |
| Due tab lists the ladder | 5 rows, four verdicts; grading drops the row to 4 |
| List tab: rows, play, remove | pass (3 rows) |
| Word-card bridge (`☆` → `Review.toggle`) | add true, has true, remove false, count back to 3 |
| `bun test` | 10 pass, 0 fail |
| `tsc --noEmit` (strict) | clean |
| `python3 -m unittest discover` | 124 OK |
| `tools/check_ui.py` | 458/458 |
| `build_apk_ui.py` | exit 0, "page parses clean" |

Not measured yet: LCP/INP/CLS, scroll frame times, memory. Those need the
harness from §7 running over every section, and reporting them for one migrated
panel would be a claim about the app that the app has not earned.

---

## 7. Remaining stages

1. Move Home + study plan into `web/app/src/` (they are already separate files).
2. Move the shell (`Panels`, navigation, toast, theme) so panel ownership is
   uniform.
3. Migrate each learning section in the matrix above, one commit each, with its
   store tests and a browser check; delete its page module in the same commit.
4. Add TanStack Query + Zod at the API boundary when the first network-backed
   panel moves (level check, account, cloud sync).
5. Add Playwright for route/visual regression once the shell is migrated, and
   record the baseline numbers then — the baseline for the remaining panels is
   still the Python page.
6. Delete the page's now-dead modules, its CSS that no migrated panel uses, and
   the `FluentifyPorts` entries as each owner moves.

Until step 3 finishes, the Adults UI is **partly** TypeScript: Review is
TypeScript; every other panel is still the page's JavaScript inside a Python
string.
