# Fluentify Adults — Listen transformation report

Date: 29 November 2026
Scope: Fluentify Adults Listen only. Kids Listen and the other Adult sections were not redesigned.

## Short version

Adults Listen is now a conversation directory. Its 19 topics are the topics that actually have a dialogue, in exactly the `phrases.json` order used by Everyday Sentences. Each of the 24 dialogues is the existing record from `daily.json`, joined by its stable id, with its own title, setting, CEFR level, speakers and bilingual transcript. Playback uses the app's existing `Speech` engine, because this build ships no recorded conversation audio; the player says that plainly and never invents a duration or word timestamps.

The BBC catalog and all BBC files are untouched and still reachable. The old CEFR sentence drills are intact under "Sentence drills A1 → C2". No audio file was deleted, because the audit found no obsolete non-BBC voice file: all 21 audio files in the repository are BBC recordings.

## A. Structural transformation

### Before

- `#lpanel` ("Listening practice A1 → C2") opened `loadListening()`, a CEFR ladder of TTS sentence drills from `listening.json`.
- Its only other route was a button to `loadBBC()`, the 52-episode BBC 6 Minute English catalog.
- Conversations existed elsewhere: 24 bilingual dialogues in `daily.json` ("Conversation of the Day"). Listen did not use them.

### After

- `#lpanel` ("Listen to real conversations") opens a conversation home:
  1. a short introduction;
  2. a topic directory;
  3. a topic's conversation collection;
  4. a dedicated conversation page;
  5. a preserved BBC entry and a preserved sentence-drill entry.
- Topic order is not a new hierarchy. The page reads `phrases.json` (the Everyday Sentences topic bank), filters it to topics that have at least one conversation, and preserves that order. No topic is renamed, reordered or invented; topics with no dialogue are simply not shown, with a line on the page saying only topics with a conversation are listed.
- Conversation ↔ topic joins are explicit in `listen_map.json` (`c001 → making_arrangements`, etc.), by stable conversation id, never by title or array position.
- Conversation ↔ transcript joins are implicit and exact: the conversation page renders the `turns` of the same `daily.json` record. Nothing is copied, so there is no second transcript to drift.
- BBC is not merged into the conversation collections. It keeps its own catalog, its own loader and its own back control, now labelled "Conversations".
- The old sentence ladder is still one tap away and still renders `listening.json` exactly as before.

## B. Conversation inventory

Order below is the displayed order (phrases.json / Everyday Sentences order). Every row is joined by id and checked by `tools/check_listen.py`.

| Topic (id) | Conversations | Conversations (id + label) | Image | Audio | Verification |
|---|---:|---|---|---|---|
| Travel & Airport (`travel`) | 4 | c009 A round-trip ticket · c011 Calling a taxi · c012 Checking into a hotel · c021 Bag drop and gate | `brand/journey-travel.jpg` | Device voice (no file) | ids exist in daily.json; 8–10 turns each; travel image present in web + APK bundles |
| Directions & Places (`directions`) | 1 | c004 Finding the museum | `brand/journey-travel.jpg` | Device voice (no file) | id exists; 10 turns; image verified |
| Restaurant & Food (`restaurant`) | 2 | c002 Coffee and a snack · c013 A table for four | `brand/journey-food.jpg` | Device voice (no file) | ids exist; 8–9 turns; image verified |
| Shopping & Money (`shopping`) | 1 | c015 Returning a sweater | `brand/journey-fashion.jpg` | Device voice (no file) | id exists; 9 turns; image verified |
| Work & Study (`work_study`) | 1 | c024 Revising for Monday | `brand/journey-work.jpg` | Device voice (no file) | id exists; 9 turns; image verified |
| Health & Doctor (`health`) | 2 | c003 At the doctor's · c014 Something for a cough | `brand/journey-health.jpg` | Device voice (no file) | ids exist; 9–10 turns; image verified; opened in the browser |
| Job & Interview (`job_work`) | 1 | c006 The first interview questions | `brand/journey-work.jpg` | Device voice (no file) | id exists; 10 turns; image verified |
| Banking & Money (`banking`) | 1 | c020 Opening an account | `brand/journey-work.jpg` | Device voice (no file) | id exists; 10 turns; image verified |
| Housing & Rent (`housing`) | 1 | c005 Renting an apartment | `brand/journey-home.jpg` | Device voice (no file) | id exists; 10 turns; image verified |
| Making Calls (`phone_calls`) | 1 | c016 A dental appointment | `brand/journey-tech.jpg` | Device voice (no file) | id exists; 9 turns; image verified |
| Problems & Complaints (`problems_complaints`) | 1 | c007 A problem with the order | `brand/journey-tech.jpg` | Device voice (no file) | id exists; 10 turns; image verified |
| Family & Friends (`family_talk`) | 1 | c022 Meeting the parents | `brand/journey-social.jpg` | Device voice (no file) | id exists; 10 turns; image verified |
| Plans & arrangements (`making_arrangements`) | 1 | c001 Weekend plans | `brand/journey-social.jpg` | Device voice (no file) | id exists; 8 turns; image verified |
| Working with people (`workplace_b1`) | 1 | c017 Monday at the coffee machine | `brand/journey-work.jpg` | Device voice (no file) | id exists; 9 turns; image verified |
| Running a meeting (`meetings_b2`) | 1 | c019 Before the deadline | `brand/journey-work.jpg` | Device voice (no file) | id exists; 9 turns; image verified |
| Academic discussion (`academic_discussion`) | 1 | c010 More time for an essay | `brand/journey-work.jpg` | Device voice (no file) | id exists; 8 turns; image verified |
| Neighbors & building life (`neighbors`) | 1 | c008 In the elevator | `brand/journey-home.jpg` | Device voice (no file) | id exists; 8 turns; image verified |
| Relationships & boundaries (`relationships_b1`) | 1 | c018 Dinner at home | `brand/journey-social.jpg` | Device voice (no file) | id exists; 10 turns; image verified |
| Feelings & empathy (`empathy_feelings`) | 1 | c023 A day that went wrong | `brand/journey-social.jpg` | Device voice (no file) | id exists; 9 turns; image verified |

Totals: 19 topics, 24 conversations, 24 transcripts, 19 topic images (12 distinct files, all pre-existing adult journey art), 0 recorded conversation audio files.

### Image policy

The app's licensed adult journey photographs were reused rather than generating unrelated stock imagery. `loading="lazy"` and `decoding="async"` keep the home grid light; every image has alternative text and the files are bundled in the APK. Where two topics share the same photograph (for example Work & Study and Job & Interview), the alt text and page heading identify the actual topic.

### Image and metadata gaps

- No conversation has a recorded audio file. This is a property of the existing content, not a missing asset introduced here. Playback uses the device's English voice.
- No conversation timing data exists, so there is no duration badge and no word-level highlight. Line-level highlighting is real: it follows the utterance that is actually being spoken.
- Missing metadata is omitted, not invented: no fake durations, listener counts, or titles beyond the short labels in `listen_map.json`, which restate each dialogue's existing `setting`.

## C. File cleanup report

Full machine-readable inventory: `docs/listen-audio-inventory.json`. BBC manifest: `docs/bbc-preservation.json`.

| Class | Count | Action |
|---|---:|---|
| Conversation audio | 0 | Nothing to retain — playback is TTS |
| BBC audio | 21 | **Always keep** (all under `tools/.cache/`, all BBC Learning English) |
| BBC catalog files | 2 | **Always keep**, byte-identical (`bbc_6min.json`, APK copy) |
| Shared application audio (Vocabulary, Pronunciation, Stories, Reading, Grammar, Chatbot, Assessment) | 0 audio files | Those sections use `Speech`, not recordings; nothing was touched |
| Obsolete non-BBC Listen audio | 0 | Nothing to remove |
| Uncertain files | 0 | — |
| **Deleted audio** | **0** | **No deletion performed** |

Why zero deletions: the repository contains no non-BBC voice recordings. The previous Listen sentence drills were already TTS; `listening.json` holds text only. Every one of the 21 `.mp3` files found by the audit is a BBC download (`6 Minute English`, `The English We Speak`, `Real Easy English`, plus the single 6 Minute English file at the cache root). Deleting any of them would violate the BBC preservation rule, so all are retained and hashed.

The inventory and BBC hashes are verified on every run of `tools/check_listen.py`. Any changed or missing BBC file fails the check.

## D. Technical report

### Files created

- `listen_map.json` — join table: topic ids, image/description/alt, conversation id → topic, English/Persian display labels. It copies no dialogue and declares no audio.
- `tools/check_listen.py` — 309 checks covering joins, order, metadata, images, BBC hashes, no-deletion, UI wiring and APK bundle parity.
- `docs/listen-audio-inventory.json` — full audio inventory (21 files, all BBC) with SHA-256.
- `docs/bbc-preservation.json` — BBC preservation manifest (catalog + audio hashes).
- `docs/listen-transformation-report.md` — this report.

### Files modified

- `webapp.py` — new `Listen` module and `#lpanel` content; `loadListening()` now opens the conversation directory; the old renderer became `loadSentenceDrills()`; BBC back control now returns to conversations; `/api/listen_map` route; `/api/phrases` now includes each topic's stable `id`.
- `build_apk_ui.py` — bundles `listen_map.json` into the offline APK data.
- `tools/check_all.py` — adds the `adult listen catalog` suite.
- `android/app/src/main/assets/www/index.html` — regenerated by `build_apk_ui.py`.
- `android/app/src/main/assets/www/data/listen_map.json` — generated bundle copy.

### Components and behaviour

- Home: introduction, 19 topic cards with real counts, BBC entry, sentence-drill entry.
- Topic: only that topic's conversations, with label, Persian label, setting, level and speaker count.
- Conversation: image, topic, level, speakers, scenario, player, transcript.
- Player: play/pause, previous/next line (seek), replay, line progress bar, four speeds (0.75/1/1.25/1.5), transcript show/hide, honest loading/failure text. No autoplay. One line at a time; `Speech.stop()` on every navigation and on panel close.
- Transcript: speaker name and dot colour, English and Persian, click a line to start there; the active line is scrolled into view.
- Persistence: speed and transcript visibility only (`fluentify.listen.v2`). No invented learning progress.
- Accessibility: progressbar with `aria-valuenow`, status with `aria-live`, pressed states on toggles, 36–40 px controls, screen-reader labels on icon-only prev/next, reduced-motion CSS.

### Performance

- No new dependency, framework or network request.
- One small JSON map (~8 KB); transcripts and dialogue text already ship in `daily.json`.
- Images are the existing compressed journey JPEGs (8–33 KB), lazy-loaded.
- No audio payload added; TTS is the same offline mechanism the app already used.

### Corrected data relationships

- Added a stable id to `/api/phrases` output, because matching Listen topics by display title would break on a rename.
- BBC back control used to say "CEFR sentences" and now says "Conversations"; it returns to the new home instead of the old drill ladder.
- Re-entering Listen from BBC or drills now repaints the conversation home. This bug was found in the browser during this work: `Listen.open()` treated any non-empty panel as an already-painted home.

## E. Build and verification

| Check | Result |
|---|---|
| `python3 build_apk_ui.py` | **PASS** — page written, 34/34 data files synced, `node --check` parses the page clean |
| `python3 tools/check_ui.py` | **PASS** — 456/456 |
| `python3 tools/check_listen.py` | **PASS** — 309/309 |
| `python3 tools/check_practice.py` | **PASS** |
| Full `tools/check_all.py` | See final turn output; only the known network-dependent BBC grader may fail without internet |
| Web runtime (Chromium, localhost) | **PASS for interface and state**: 19 topics in order; Health topic → "At the doctor's" with 10 turns and the health image; back/back returns home; BBC renders 52 playable episode rows; BBC back returns to all 19 topics; sentence drills render (23 A1 rows) and return; transcript toggle and 1.5× choice persist; closing the panel stops speech state and reopening shows home |
| Audio output in this browser | **Not heard**: the headless Chromium instance exposes 0 speech voices, so pressing Play exercised and displayed the failure state ("This device could not play the voice…"), not sound. The native Android voice path is the app's existing `Speech`/`AndroidTTS` route |
| Android APK compile | Not run here (no Gradle build attempted); the offline bundle was regenerated and its map/BBC copies and page wiring were verified. The APK's runtime TTS and WebView playback require an installed build to confirm |
| Kids Listen | Code path untouched (`Kids.listening()` still owns it); static checks and the Kids suite cover it, not a manual Kids session |
| Everyday Sentences | Data untouched; the Listen page only reads the topic order. The `/api/phrases` addition is an extra `id` field |
| BBC | 52 episodes still listed; catalog and APK copy match SHA-256 in `docs/bbc-preservation.json`; all 21 BBC audio files present and hashed |

### Acceptance checklist

- [x] Listen is conversation-centred.
- [x] Existing conversations, transcripts, speakers, levels and settings preserved and reused in place.
- [x] Topics follow the actual Everyday Sentences sequence (filtered to real conversations).
- [x] Every displayed conversation has a verified topic relationship by id.
- [x] Every topic and every conversation has its own image (see the revision below; the shared journey art was replaced).
- [x] Transcript and playback are connected without fabricated timestamps.
- [x] Play/pause, line seek, replay, speeds, loading/error states, one-at-a-time playback and stop-on-leave are implemented.
- [x] BBC content and all BBC files preserved, hashed and reachable.
- [x] No unverified deletion; zero audio files deleted; no shared asset touched.
- [x] Offline bundle regenerated with the new map and page.
- [x] Web interface validated in a browser.
- [ ] Physical Android APK playback validated — not performed in this environment.
- [x] Kids and Everyday Sentences code/content unchanged.
- [x] Complete cleanup and verification report exists.

## Remaining limitations

1. **No recorded conversation audio exists.** This is the central limitation. The section is conversation-based in content and interaction, but the voices are the device's TTS, not actors. Adding real recordings later only needs an audio field and an id-based join; the current UI deliberately does not pretend they exist.
2. **No scrubbable timeline, duration or word timestamps.** Speech has no seekable media clock. The progress bar represents lines, and highlighting follows the spoken line. A future recorded-audio version can add real time and word sync.
3. **2.0× is not offered.** `Speech.speak` clamps rate to 1.5 by design across the app; offering 2× would silently play at 1.5. The UI says the voice stops at 1.5×.
4. **Volume control is absent.** The TTS API exposes no volume control here; the device's own volume keys remain the control.
5. **APK not installed/tested.** The offline page was regenerated and checked, but WebView audio and native TTS completion timing need a real device run.


## Revision: distinct imagery, a fixed cover, no sentence drills

The first pass reused the twelve `brand/journey-*.jpg` photographs. That meant
five topics showed the same `journey-work.jpg`, four showed `journey-social.jpg`,
and every conversation inside a topic repeated that topic's picture: in a topic
with four dialogues the thumbnail was the same four times. It read as a bug
because it was one.

What changed:

1. **One picture per part.** `brand/listen/` now holds 44 purpose-made images:
   `hero.jpg` for the cover, `topic-<id>.jpg` for each of the 19 topics, and
   `talk-cNNN.jpg` for each of the 24 conversations. `listen_map.json` names
   every path, and `tools/check_listen.py` fails if two topics share an image,
   if two conversations share one, if a conversation reuses its topic's picture,
   or if a named file is missing from the web or APK bundle.
2. **The cover is laid out as a cover.** The hero image is now an absolutely
   positioned, `object-fit: cover` layer inside a shaped banner with a fixed
   aspect ratio (196px minimum on a phone, `16/6` from 700px up) and a gradient
   scrim under the text. Previously a square 256px stock photo was stretched
   across a wide, short card, so it read as a cropped smear. The banner now
   carries a small live summary (topics, conversations, listened) instead of
   only a headline.
3. **The A1→C1 sentence drills are gone.** The entry card, the
   `loadSentenceDrills()` renderer and its `#lpanel .lrow` search hook were
   removed from the section; the new page has its own topic search, so the
   generic panel search no longer attaches to it. The drills data file
   (`listening.json`) is untouched and still used by the practice drills and
   the level check elsewhere in the app.
4. **The section was rebuilt around the dialogue.**
   - Home: cover, search over topics and conversation titles, CEFR filter
     chips built from the real levels, and a grid of topic cards with a level
     badge, a listened count and a two-line description.
   - Topic: a header panel with the topic's level range plus a responsive card
     grid; each card carries its own image, setting, level, line count and a
     `✓ listened` mark.
   - Conversation: a stage with the conversation image, speaker chips, the
     player (play/pause, line step, replay, line progress, speed, transcript
     and Persian toggles), the dialogue's existing `key` phrases as tap-to-hear
     buttons, its existing `notes` as a collapsible language-notes block, and
     the transcript with speaker initials and line numbers.
   - Listened state, speed, transcript and Persian preferences persist locally
     (`fluentify.listen.v3`). No timestamps are invented: the voice and the
     transcript are still line-synchronised only.
5. **BBC and Kids are untouched.** The BBC entry still opens the preserved
   catalog; the Kids branch never reaches this module.
6. **Verification.** `tools/check_listen.py` passes all 369 checks (up from 246,
   with the new uniqueness/path checks), `tools/check_ui.py` passes 456/456,
   and the rebuilt APK page parses clean. The browser preview was checked at
   390px and 1180px: 19 distinct topic images, all four Travel cards with four
   distinct images, no broken images and no horizontal overflow. The STT
   harness keeps its one pre-existing, network-only failure
   (`URLError: Connection refused`); the Android device itself was not run.
