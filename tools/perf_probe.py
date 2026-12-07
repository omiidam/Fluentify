#!/usr/bin/env python3
"""Measure the real offline page in Chromium, the same file the APK ships.

    python3 tools/perf_probe.py --label baseline
    python3 tools/perf_probe.py --label after --compare docs/backend/perf_baseline.json

What it measures, and how:

  * cold start: a fresh browser profile, the page loaded from a local server
    that serves `android/app/src/main/assets/www` byte for byte (the same file
    the WebView reads), at a 412x915 phone viewport with 4x CPU throttling;
  * time to interactive: from navigation start until the boot overlay is out
    of the tree, which is when Fluentify first becomes usable;
  * navigation: the click on the Vocabulary nav button to a painted panel;
  * scroll: 90 requestAnimationFrame deltas while the Vocabulary panel is
    scrolled, reported as p50/p95/slow-frame share;
  * work done: long tasks, layout and style-recalc counts, DOM nodes, JS heap;
  * transfer: every request and the bytes it carried.

What it does not measure: Android. Headless Chromium on a desktop CPU under
`Emulation.setCPUThrottlingRate` is a reproducible proxy, not a phone's
renderer, GPU or memory pressure. Every number this writes is labelled
`"environment": "desktop-chromium"` for that reason, and the report compares
before/after only within that environment.
"""

from __future__ import annotations

import argparse
import asyncio
import http.server
import json
import os
import shutil
import socket
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WWW = ROOT / "android" / "app" / "src" / "main" / "assets" / "www"
OUT = ROOT / "docs" / "backend"

CHROME = shutil.which("google-chrome") or shutil.which("google-chrome-stable") \
    or shutil.which("chromium") or shutil.which("chromium-browser")

INSTRUMENT = r"""
window.__perf = { start: performance.now(), longTasks: 0, longTaskMs: 0,
                  fcp: null, lcp: null, bootGoneAt: null };
try {
  new PerformanceObserver((list) => {
    for (const e of list.getEntries()) {
      if (e.name === 'first-contentful-paint') window.__perf.fcp = e.startTime;
    }
  }).observe({ type: 'paint', buffered: true });
  new PerformanceObserver((list) => {
    for (const e of list.getEntries()) {
      window.__perf.longTasks += 1;
      window.__perf.longTaskMs += e.duration;
    }
  }).observe({ type: 'longtask', buffered: true });
} catch (e) {}
(function watch() {
  if (!window.__perf) return requestAnimationFrame(watch);
  if (!window.__perf.hooked && typeof Boot === 'object' && Boot && Boot.ready) {
    window.__perf.hooked = true;
    const real = Boot.ready;
    Boot.ready = function () {
      if (!window.__perf.bootReadyAt) window.__perf.bootReadyAt = performance.now();
      return real.apply(Boot, arguments);
    };
  }
  if (document.getElementById('boot')) {
    if (!window.__perf.bootSeen) {
      window.__perf.bootSeen = true;
      window.__perf.bootSeenAt = performance.now();
    }
    requestAnimationFrame(watch);
  } else if (window.__perf.bootSeen) {
    window.__perf.bootGoneAt = performance.now();
  }
})();
"""


class CountingHandler(http.server.SimpleHTTPRequestHandler):
    """Serves the APK's asset tree and records what the page actually asked for."""

    transfers: list[dict] = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WWW), **kwargs)

    def log_message(self, *args):
        pass

    def _note(self):
        path = self.path.split("?")[0]
        length = self.headers.get("Content-Length")
        if self.command != "GET":
            return
        target = Path(self.directory) / path.lstrip("/")
        try:
            size = target.stat().st_size
        except OSError:
            size = int(length) if length and length.isdigit() else 0
        type(self).transfers.append({"path": path, "bytes": size})

    def do_GET(self):
        self._note()
        return super().do_GET()


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def start_server() -> tuple[http.server.ThreadingHTTPServer, int]:
    port = _free_port()
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), CountingHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, port


class Cdp:
    """A very small DevTools client: one browser, one page target."""

    def __init__(self, ws, session_id: str):
        self.ws = ws
        self.session = session_id
        self.seq = 0
        self.events: list[dict] = []

    async def send(self, method: str, **params) -> dict:
        self.seq += 1
        ident = self.seq
        message = {"id": ident, "method": method, "params": params}
        if self.session:
            message["sessionId"] = self.session
        await self.ws.send(json.dumps(message))
        while True:
            reply = json.loads(await self.ws.recv())
            if reply.get("id") == ident:
                if "error" in reply:
                    raise RuntimeError(f"{method}: {reply['error']}")
                return reply.get("result", {})
            self.events.append(reply)

    async def wait_event(self, method: str, timeout: float = 20) -> dict | None:
        """Wait for one protocol event, keeping everything else buffered."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            for i, event in enumerate(self.events):
                if event.get("method") == method:
                    return self.events.pop(i)
            try:
                reply = json.loads(await asyncio.wait_for(self.ws.recv(), 0.2))
            except asyncio.TimeoutError:
                continue
            if reply.get("method") == method:
                return reply
            self.events.append(reply)
        return None

    async def drain(self, seconds: float) -> None:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            try:
                self.events.append(json.loads(await asyncio.wait_for(self.ws.recv(), 0.2)))
            except asyncio.TimeoutError:
                continue

    async def evaluate(self, expression: str, await_promise: bool = False):
        result = await self.send(
            "Runtime.evaluate", expression=expression, returnByValue=True,
            awaitPromise=await_promise, userGesture=True)
        if "exceptionDetails" in result:
            raise RuntimeError(result["exceptionDetails"].get("text"))
        return result.get("result", {}).get("value")


async def wait_document(page: "Cdp", port: int) -> None:
    """Wait for the committed document to be parsed and carrying the overlay.

    The page is 2.8 MB and parses progressively: for a while the body is still
    empty, so "no #boot" would be true long before the app exists.
    """
    for _ in range(600):
        state = await page.evaluate(
            "({ href: location.href, rs: document.readyState,"
            " boot: !!document.getElementById('boot') })")
        if (state and f"127.0.0.1:{port}" in str(state.get("href"))
                and state.get("rs") != "loading" and state.get("boot")):
            return
        await asyncio.sleep(0.05)


async def measure_once(args, port: int, warm: bool) -> dict:
    import websockets

    profile = Path(tempfile.mkdtemp(prefix="fluentify-chrome-"))
    chrome = subprocess.Popen(
        [CHROME, "--headless=new", "--remote-debugging-port=0",
         f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
         "--disable-background-networking", "--disable-component-update",
         "--disable-extensions", "--disable-sync", "--mute-audio",
         "--window-size=412,915", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        port_file = profile / "DevToolsActivePort"
        for _ in range(100):
            if port_file.exists() and port_file.read_text().strip():
                break
            if chrome.poll() is not None:
                raise RuntimeError("chrome exited before the debug port opened")
            time.sleep(0.05)
        dev_port = port_file.read_text().splitlines()[0]
        import urllib.request
        with urllib.request.urlopen(f"http://127.0.0.1:{dev_port}/json/version") as res:
            ws_url = json.load(res)["webSocketDebuggerUrl"]
        async with websockets.connect(ws_url, max_size=50_000_000) as ws:
            browser = Cdp(ws, "")
            target = await browser.send("Target.createTarget", url="about:blank")
            attached = await browser.send(
                "Target.attachToTarget", targetId=target["targetId"], flatten=True)
            page = Cdp(ws, attached["sessionId"])

            await page.send("Page.enable")
            await page.send("Runtime.enable")
            await page.send("Performance.enable")
            await page.send("Emulation.setDeviceMetricsOverride",
                            width=412, height=915, deviceScaleFactor=2.625, mobile=True)
            await page.send("Emulation.setTouchEmulationEnabled", enabled=True)
            await page.send("Emulation.setCPUThrottlingRate", rate=args.cpu_throttle)
            if args.low_end:
                # The page reads hardwareConcurrency to decide whether it can
                # afford backdrop blur; this makes it a four-core phone.
                await page.send("Page.addScriptToEvaluateOnNewDocument", source="""
                    try {
                      Object.defineProperty(navigator, 'hardwareConcurrency',
                        { get: () => 4, configurable: true });
                      Object.defineProperty(navigator, 'deviceMemory',
                        { get: () => 4, configurable: true });
                    } catch (e) {}
                """)
            await page.send("Page.addScriptToEvaluateOnNewDocument", source=INSTRUMENT)

            url = f"http://127.0.0.1:{port}/index.html"
            CountingHandler.transfers = []
            # A warm start is a reload of a page that has already run once.
            # The first load only gets that page into memory; its timings are
            # thrown away and the reload is what this run reports.
            if warm:
                await page.send("Page.navigate", url=url)
                await page.wait_event("Page.frameNavigated", timeout=30)
                await wait_document(page, port)

            started = time.monotonic()
            page.events.clear()
            if warm:
                await page.send("Page.reload", ignoreCache=False)
            else:
                await page.send("Page.navigate", url=url)
            # Both kinds of start begin with a commit; without waiting for it
            # the poll below reads the *previous* document (it is still alive
            # while a reload is in flight) and reports a 20 ms "start".
            await page.wait_event("Page.frameNavigated", timeout=30)

            await wait_document(page, port)

            # Wait for the boot overlay to leave the tree: that is the first
            # usable frame, not DOMContentLoaded.
            boot_gone = None
            deadline = time.monotonic() + args.boot_timeout
            while time.monotonic() < deadline:
                state = await page.evaluate(
                    "(() => { const b = document.getElementById('boot');"
                    " const p = window.__perf || {};"
                    " return { gone: !b, goneAt: p.bootGoneAt,"
                    " seenAt: p.bootSeenAt, t: performance.now() }; })()")
                if state and state.get("gone"):
                    boot_gone = state.get("goneAt") or state.get("t")
                    break
                await asyncio.sleep(0.05)
            wall = (time.monotonic() - started) * 1000

            page_state = await page.evaluate(r"""(() => {
              const nav = performance.getEntriesByType('navigation')[0] || {};
              const paints = performance.getEntriesByType('paint');
              const mem = performance.memory || {};
              const boot = window.__perf || {};
              return {
                bootReadyAt: boot.bootReadyAt,
                href: location.href,
                title: document.title,
                bodyLen: (document.body && document.body.innerHTML.length) || 0,
                readyState: document.readyState,
                htmlLen: document.documentElement.outerHTML.length,
                navEntries: performance.getEntriesByType('navigation').length,
                paintEntries: paints.map(p => p.name + ':' + Math.round(p.startTime)),
                bootSeen: boot.bootSeen, bootSeenAt: boot.bootSeenAt,
                bootReadyAt: boot.bootReadyAt,
                bootGoneAt: boot.bootGoneAt,
                visibility: document.visibilityState,
                domContentLoaded: nav.domContentLoadedEventEnd,
                loadEvent: nav.loadEventEnd,
                ttfb: nav.responseStart,
                fcp: (paints.find(p => p.name === 'first-contentful-paint') || {}).startTime ?? boot.fcp,
                longTasks: boot.longTasks, longTaskMs: boot.longTaskMs,
                lastResourceEnd: Math.max(0, ...performance.getEntriesByType('resource')
                  .map(r => r.responseEnd)),
                resourceCount: performance.getEntriesByType('resource').length,
                slowestResources: performance.getEntriesByType('resource')
                  .sort((a, b) => b.duration - a.duration).slice(0, 4)
                  .map(r => ({ name: r.name.split('/').pop(), ms: Math.round(r.duration) })),
                nodes: document.getElementsByTagName('*').length,
                heapMB: mem.usedJSHeapSize ? mem.usedJSHeapSize / 1048576 : null,
                scrollHeight: document.documentElement.scrollHeight,
                clientWidth: document.documentElement.clientWidth,
                overflowing: Array.from(document.querySelectorAll('body *'))
                  .filter(el => el.getBoundingClientRect().right > document.documentElement.clientWidth + 1)
                  .slice(0, 5).map(el => (el.id || el.className || el.tagName).toString().slice(0, 60))
              };
            })()""")

            nav = await page.evaluate(r"""new Promise((resolve) => {
              const btn = document.getElementById('vtoggle');
              if (!btn) return resolve({ error: 'no vtoggle' });
              const t0 = performance.now();
              btn.click();
              let frames = 0;
              const tick = () => {
                frames += 1;
                const panel = document.getElementById('vpanel');
                const open = panel && panel.offsetHeight > 0 &&
                  (panel.textContent || '').trim().length > 0;
                if ((open && frames >= 2) || frames > 120) {
                  return resolve({ ms: performance.now() - t0, frames,
                                   painted: !!open });
                }
                requestAnimationFrame(tick);
              };
              requestAnimationFrame(tick);
            })""", await_promise=True)

            if args.experiment == "no-backdrop":
                await page.evaluate(
                    "(() => { const st = document.createElement('style');"
                    " st.id = 'perf-experiment';"
                    " st.textContent = '*{backdrop-filter:none!important;"
                    "-webkit-backdrop-filter:none!important}';"
                    " document.head.appendChild(st); })()")

            scroll = await page.evaluate(r"""new Promise((resolve) => {
              const el = document.getElementById('vpanel') ||
                         document.scrollingElement;
              if (!el) return resolve({ error: 'no scroller' });
              el.scrollTop = 0;
              const deltas = [];
              let last = performance.now(), i = 0;
              const step = () => {
                const now = performance.now();
                deltas.push(now - last);
                last = now;
                el.scrollTop = el.scrollTop + 48;
                if (++i < 90) requestAnimationFrame(step);
                else resolve({ deltas, scrollHeight: el.scrollHeight,
                               clientHeight: el.clientHeight });
              };
              requestAnimationFrame(step);
            })""", await_promise=True)

            perf_lite = await page.evaluate(
                "document.documentElement.classList.contains('perf-lite')")
            metrics = await page.send("Performance.getMetrics")
            values = {m["name"]: m["value"] for m in metrics.get("metrics", [])}

        deltas = sorted(scroll.get("deltas") or [])
        def pct(p):
            if not deltas:
                return None
            k = min(len(deltas) - 1, max(0, int(round((p / 100) * (len(deltas) - 1)))))
            return round(deltas[k], 2)

        transfers = CountingHandler.transfers
        return {
            "environment": "desktop-chromium",
            "chrome": CHROME_VERSION,
            "cpuThrottle": args.cpu_throttle,
            "viewport": "412x915 @2.625",
            "warm": warm,
            "experiment": args.experiment,
            "lowEnd": bool(args.low_end),
            "perfLite": perf_lite,
            "bootOverlayMs": round(boot_gone, 1) if boot_gone else None,
            "wallMs": round(wall, 1),
            "ttfbMs": round(page_state.get("ttfb") or 0, 1),
            "fcpMs": round(page_state.get("fcp") or 0, 1),
            "domContentLoadedMs": round(page_state.get("domContentLoaded") or 0, 1),
            "loadEventMs": round(page_state.get("loadEvent") or 0, 1),
            "navVocabularyMs": round(nav.get("ms") or 0, 1),
            "navPainted": bool(nav.get("painted")),
            "lastResourceEndMs": round(page_state.get("lastResourceEnd") or 0, 1),
            "resourceCount": page_state.get("resourceCount"),
            "slowestResources": page_state.get("slowestResources"),
            "longTasks": page_state.get("longTasks"),
            "longTaskMs": round(page_state.get("longTaskMs") or 0, 1),
            "layoutCount": values.get("LayoutCount"),
            "recalcStyleCount": values.get("RecalcStyleCount"),
            "taskDurationMs": round((values.get("TaskDuration") or 0) * 1000, 1),
            "nodes": page_state.get("nodes"),
            "heapMB": round(page_state.get("heapMB") or 0, 2),
            "scroll": {
                "p50": pct(50), "p95": pct(95), "max": pct(100),
                "slowShare": round(sum(1 for d in deltas if d > 16.7) / len(deltas), 3)
                if deltas else None,
                "frames": len(deltas),
                "contentHeight": (scroll.get("scrollHeight"), scroll.get("clientHeight")),
            },
            "overflowing": page_state.get("overflowing"),
            "debug": {k: page_state.get(k) for k in
                      ("href", "title", "bodyLen", "htmlLen", "readyState",
                       "visibility", "navEntries", "paintEntries", "bootSeenAt",
                       "bootGoneAt", "bootReadyAt")},
            "requests": len(transfers),
            "transferKB": round(sum(t["bytes"] for t in transfers) / 1024, 1),
            "requestList": transfers,
            "largest": sorted(
                ({"path": t["path"], "kb": round(t["bytes"] / 1024, 1)} for t in transfers),
                key=lambda t: -t["kb"])[:5],
            "profile": str(profile),
        }
    finally:
        chrome.terminate()
        try:
            chrome.wait(timeout=10)
        except subprocess.TimeoutExpired:
            chrome.kill()
        shutil.rmtree(profile, ignore_errors=True)


def median(values: list[float]) -> float | None:
    clean = [v for v in values if isinstance(v, (int, float))]
    return round(statistics.median(clean), 1) if clean else None


def aggregate(runs: list[dict]) -> dict:
    keys = ["bootOverlayMs", "wallMs", "ttfbMs", "fcpMs", "domContentLoadedMs",
            "loadEventMs", "navVocabularyMs", "longTasks", "longTaskMs",
            "layoutCount", "recalcStyleCount", "nodes", "heapMB", "requests",
            "transferKB"]
    out = {key: median([r.get(key) for r in runs]) for key in keys}
    out["scroll"] = {
        "p50": median([(r.get("scroll") or {}).get("p50") for r in runs]),
        "p95": median([(r.get("scroll") or {}).get("p95") for r in runs]),
        "max": median([(r.get("scroll") or {}).get("max") for r in runs]),
        "slowShare": median([(r.get("scroll") or {}).get("slowShare") for r in runs]),
    }
    out["environment"] = "desktop-chromium"
    out["cpuThrottle"] = runs[0].get("cpuThrottle") if runs else None
    out["runs"] = len(runs)
    out["largest"] = runs[0].get("largest") if runs else []
    out["requestList"] = runs[0].get("requestList") if runs else []
    out["overflowing"] = runs[0].get("overflowing") if runs else []
    return out


def main() -> int:
    global CHROME_VERSION
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", default="run")
    parser.add_argument("--repeat", type=int, default=3)
    parser.add_argument("--cpu-throttle", type=float, default=4)
    parser.add_argument("--boot-timeout", type=float, default=25)
    parser.add_argument("--out", default="")
    parser.add_argument("--compare", default="")
    parser.add_argument("--low-end", action="store_true",
                        help="emulate a 4-core device so the page enables perf-lite")
    parser.add_argument("--experiment", default="none",
                        choices=("none", "no-backdrop"))
    args = parser.parse_args()
    if not CHROME:
        print("no Chrome/Chromium on PATH: this probe needs one")
        return 2
    CHROME_VERSION = subprocess.run(
        [CHROME, "--version"], capture_output=True, text=True).stdout.strip()

    httpd, port = start_server()
    print(f"serving {WWW.relative_to(ROOT)} on 127.0.0.1:{port} · {CHROME_VERSION} · "
          f"CPU x{args.cpu_throttle}")
    cold, warm = [], []
    try:
        for i in range(args.repeat):
            run = asyncio.run(measure_once(args, port, warm=False))
            cold.append(run)
            print(f"  cold {i + 1}: boot {run['bootOverlayMs']} ms · FCP {run['fcpMs']} ms · "
                  f"nav {run['navVocabularyMs']} ms · scroll p95 {run['scroll']['p95']} ms · "
                  f"heap {run['heapMB']} MB · transfer {run['transferKB']} KB")
            warm_run = asyncio.run(measure_once(args, port, warm=True))
            warm.append(warm_run)
            print(f"  warm {i + 1}: reload {warm_run['loadEventMs']} ms · "
                  f"FCP {warm_run['fcpMs']} ms")
    finally:
        httpd.shutdown()

    payload = {
        "label": args.label,
        "measuredAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "asset": str(WWW.relative_to(ROOT) / "index.html"),
        "cold": aggregate(cold),
        "warm": aggregate(warm),
        "raw": {"cold": cold, "warm": warm},
    }
    out = Path(args.out) if args.out else OUT / f"perf_{args.label}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"\nwrote {out.relative_to(ROOT)}")
    if args.compare:
        before = json.loads(Path(args.compare).read_text(encoding="utf-8"))
        print(comparison_table(before["cold"], payload["cold"]))
    return 0


def comparison_table(before: dict, after: dict) -> str:
    rows = [
        ("Boot overlay → usable", "bootOverlayMs", "ms"),
        ("First contentful paint", "fcpMs", "ms"),
        ("Vocabulary navigation", "navVocabularyMs", "ms"),
        ("Scroll frame p95", "scroll.p95", "ms"),
        ("Slow-frame share", "scroll.slowShare", ""),
        ("Long tasks", "longTasks", ""),
        ("Layouts", "layoutCount", ""),
        ("Style recalcs", "recalcStyleCount", ""),
        ("DOM nodes", "nodes", ""),
        ("JS heap", "heapMB", "MB"),
        ("Transfer", "transferKB", "KB"),
    ]

    def get(payload, path):
        cur = payload
        for part in path.split("."):
            cur = (cur or {}).get(part) if isinstance(cur, dict) else None
        return cur

    lines = ["", "| Metric | Before | After | Change |", "|---|---:|---:|---:|"]
    for label, path, unit in rows:
        a, b = get(before, path), get(after, path)
        if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
            lines.append(f"| {label} | {a} | {b} | — |")
            continue
        if a:
            change = f"{(b - a) / a * 100:+.0f}%"
        else:
            change = "—"
        lines.append(f"| {label} | {a}{unit} | {b}{unit} | {change} |")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
