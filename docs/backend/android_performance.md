# Android performance: measured where possible, fixed where proven

Status first: **no Android device or emulator was available on this host**
(`adb devices` lists nothing, and the workspace has no AVD). Nothing in this
document is a phone measurement. The APK builds, and the shipped page was
measured byte-for-byte in desktop Chromium 158 at a 412×915 phone viewport with
`Emulation.setCPUThrottlingRate(4)`. Those numbers are a reproducible proxy and
are labelled as such everywhere they appear. `MainActivity.kt` changes are
compile-verified only (`.app:assembleDebug`), not device-verified.

## 1. What the app actually is

```
tap → Android
      └─ MainActivity.onCreate                      (single activity, single WebView)
          ├─ WebViewAssetLoader serves assets/www over
          │  https://appassets.androidplatform.net/  (same-origin fetch)
          ├─ settings: JS + DOM storage, file/content access off,
          │  renderer priority IMPORTANT, 4 @JavascriptInterface bridges
          │  (TTS, STT, Print, Secure)
          ├─ WebViewClient.onRenderProcessGone → recoverFromRendererLoss
          └─ loadUrl(index.html)  2.76 MB single document
                                    ├─ 0.96 MB inline CSS (53 backdrop-filters)
                                    ├─ 1.79 MB inline JS  (React app + shell)
                                    ├─ boot.js (inlined)  5 s floor / 8 s ceiling
                                    └─ 33 asset requests, 11.3 MB, 17 JSON files
                                        parsed before Home is shown

User input → Android input → WebView renderer → one JS event handler
          → panel state (plain DOM classes) / React deck
          → DOM + CSS paint → GPU composite
```

There is no Python in the device path: the APK is fully offline (`bot.js`, the
bundled JSON, device TTS/STT). `server/` and `webapp.py` serve the web build and
the cloud routes; neither is on the phone's startup or navigation path, so no
backend change could have improved the reported lag.

## 2. Baseline measured on the shipped page

Chromium 158 · 412×915 @2.625 · CPU ×4 · local HTTP serving `assets/www` · cold
run = fresh profile, warm = reload in the same profile. Medians of the runs in
`docs/backend/perf_baseline.json`.

| Metric | Cold | Warm |
|---|---:|---:|
| First contentful paint | 482 ms | 814 ms |
| Last subresource finished | 2 480 ms | — |
| Boot overlay leaves (usable) | 7 502 ms | 7 319 ms |
| Vocabulary button → painted panel | 124 ms | — |
| Scroll frame p50 / p95 / max | 61.8 / 72.7 / 115.4 ms | 57.7 / 71.0 / 115.2 ms |
| Frames over 16.7 ms | 100 % | 100 % |
| Long tasks | 6.5 | — |
| Layouts / style recalcs | 136 / 484 | — |
| DOM nodes after boot | ~4 900 | same |
| JS heap | 26 MB | 26 MB |
| Cold-start transfer | 11.6 MB (33 requests) | — |

The absolute frame numbers are inflated by software rendering plus the 4× CPU
throttle; all comparisons below are within this same environment.

## 3. Confirmed bottlenecks

### 3.1 The opening card holds a finished app for five seconds — the largest cost

`web/boot/boot.ts` sets `FLOOR_MS = 5000`, and `Boot.maybe()` does not dismiss
the overlay until floor **and** data **and** bar-at-100 % are all true. The
measured last subresource finishes at **2.48 s**; the overlay leaves at
**7.4–7.9 s**. About five of those seconds are the floor and the bar easing, not
work. On the phone the same floor applies and the APK reads its JSON from local
storage rather than HTTP, so the fraction of dead time is at least as large.

This was **not changed**: the five seconds is an explicit owner decision, pinned
by `tools/check_ui.py` ("the boot card runs for the five seconds the owner asked
for"). The code is one constant:

```ts
const FLOOR_MS = 5000;   // → 2400 keeps the card and its entrance, cuts ~2.6 s
```

That change is recommended, with the measured data above, and needs the owner's
sign-off rather than a silent override.

### 3.2 Backdrop blur under the scrolling surface

A controlled experiment on the same page: with every `backdrop-filter` removed
after load, Vocabulary scroll p95 fell from **72.7 ms to 35–47 ms** (~40–50 %)
with no change to frame count or content. Each blurred layer composited under a
moving surface is a full extra pass, which is exactly the "slow, inconsistent
scrolling" symptom on mid-range phones.

Implemented: `html.perf-lite` disables `backdrop-filter` (only that property —
colour, border, shadow and gradient stay) when `navigator.hardwareConcurrency
<= 4` or `navigator.deviceMemory <= 4`. Capable phones keep the full glass.

Measured with a 4-core/4 GB device emulation (`--low-end`), medians of 2 cold
runs (`docs/backend/perf_perf-lite.json`):

| Vocabulary scroll | Before (blur on) | After (perf-lite) |
|---|---:|---:|
| p50 | 61.8 ms | 23.3 ms |
| p95 | 72.7 ms | 36.2 ms |
| max | 115.4 ms | 57.3 ms |
| Vocabulary navigation | 124 ms | 130 ms (unchanged) |

### 3.3 Renderer recovery leaked the dead WebView and lost the learner's place

`recoverFromRendererLoss` removed the dying view from its parent and then built a
replacement, but only called `dying.destroy()` in the give-up branch. Every
other recovery kept a full Chromium view, its Activity reference and its JS heap
alive for the rest of the session — on the device already being killed for
memory. The crash/kill distinction (`RenderProcessGoneDetail.didCrash()`) was
discarded, and the reload always targeted Home, so a learner mid-lesson lost the
section. A recovery that began while the Activity was finishing could also race
`onFinish()` with a new `setContentView`.

Fixed in `MainActivity.kt`:

* the dead instance is detached **and destroyed** on every path, before anything
  is rebuilt; nothing reuses it;
* `didCrash()` is logged (`FluentifyWeb`) and shown in the toast;
* recovery returns immediately when `isFinishing`/`isDestroyed`;
* the bounded-restart policy (3 per 60 s, then a native Reload card) is
  preserved unchanged;
* the page records the open section in `sessionStorage` (one line in the single
  place panel visibility changes, `Panels.set`), and recovery loads
  `index.html?recover=1`, where `Panels.resume()` reopens it — normal launches
  still land on Home;
* `onSaveInstanceState` now saves the WebView state and `onCreate` restores it,
  so process death returns to the same document instead of a blank load.

## 4. Everything else that was checked and left alone

* Boot data set (17 files, 11.3 MB): each file is consumed by the engine build
  or by `loadAllSections` before the bar reaches 100 %. Deferring the four
  biggest (`journeys.json` 1.87 MB, `path.json` 1.44 MB, `spell.json` 0.97 MB,
  `slang.json` 0.98 MB) would cut ~5 MB of startup parse, but each is wired into
  a loader whose section currently expects it to be warm; that is a product
  change that needs a device to verify it does not reintroduce empty panels.
  Not done.
* Single WebView, no `loadUrl` in the navigation path: section switches are DOM
  class changes, so there is no reload-per-section to remove.
* Audio is device TTS/streamed BBC, not bundled; no decode cost at startup.
* Python endpoints and SQLite: not on the offline path, and no evidence from a
  device implicated them. Left untouched.
* `100vh` appears once (`max-height: calc(100vh - 20px)`), with `--vh` already
  defined from `100dvh`; `adjustResize` + `configChanges` are set. No clipping
  fix was attempted without a device to reproduce the clipping.

## 5. Reproducing

```
python3 tools/perf_probe.py --label baseline --repeat 3
python3 tools/perf_probe.py --label perf-lite --repeat 3 --low-end
cd android && ./gradlew :app:assembleDebug      # Kotlin compiles
```

`tools/perf_probe.py` serves `assets/www`, drives Chrome over the DevTools
protocol (device metrics, CPU throttle, long tasks, paint, heap, transfer), and
writes `docs/backend/perf_<label>.json` with a before/after table when given
`--compare`.

## 6. What is still unverified

No device means no cold-start timing from the launcher, no frame-overrun
histograms, no ANR/crash log, no renderer memory measurements, no keyboard or
cutout checks, and no before/after on the exact symptoms' hardware. The boot
floor remains the top candidate and is the first thing to change once the owner
agrees. Everything above is desktop-Chromium evidence, and only the Kotlin
changes and the visible page behaviour (recovery flow exercised in Chromium)
have been verified at all.
