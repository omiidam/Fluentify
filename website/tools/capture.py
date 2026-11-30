"""Capture clean Fluentify screenshots with headless Chrome, over raw CDP.

The screenshots used by the marketing site have to come from the real app, and
an ordinary screenshot of a browser that has extensions loaded carries the
extension's badge over the app's own logo. Headless Chrome loads no extensions,
so this drives it directly: one WebSocket to the page target, a click on the
app's own navigation button, then Page.captureScreenshot.

    python3 webapp.py &                          # the app, on :8765
    python3 website/tools/capture.py             # writes website/assets/img/screens/

Standard library only, like the rest of the project. The WebSocket client below
is deliberately minimal: no fragmentation, no continuation frames, text frames
only for the commands and one big binary frame per screenshot.
"""

from __future__ import annotations

import base64
import json
import os
import pathlib
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request

APP = "http://127.0.0.1:8765/"
OUT = pathlib.Path(__file__).resolve().parent.parent / "assets" / "img" / "screens"
PORT = 9333

# name, viewport (w, h), scale, what to click (aria-label prefix), settle seconds
SHOTS = [
    ("today", (430, 900), 2, None, 1.4),
    ("vocabulary", (430, 900), 2, "Vocabulary", 1.4),
    ("reading", (430, 900), 2, "Reading", 1.4),
    ("level", (430, 900), 2, "Level check", 1.4),
    ("grammar", (430, 900), 2, "Grammar", 1.4),
    ("desktop", (1280, 800), 1, None, 1.4),
]

KIDS_SHOTS = [
    ("kids-today", (430, 900), 2, None, 1.6),
    ("kids-words", (430, 900), 2, "Words", 1.4),
    ("kids-stories", (430, 900), 2, "Stories", 1.4),
    ("kids-desktop", (1280, 800), 1, None, 1.6),
]

# A demo adult account, created through the app's own sign-up gate so every
# field and band is the real thing. No personal data: the app's own placeholder
# name and address.
ADULT = ("Sara Ahmadi", "sara", "sara@example.com", "16", "RiverStone7!")
KIDS = ("Sara Ahmadi", "sara", "sara@example.com", "9", "RiverStone7!")


class WS:
    """The smallest WebSocket client that can carry CDP commands."""

    def __init__(self, url: str) -> None:
        _, _, rest = url.partition("://")
        hostport, _, path = rest.partition("/")
        host, _, port = hostport.partition(":")
        self.sock = socket.create_connection((host, int(port)), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (
            f"GET /{path} HTTP/1.1\r\nHost: {hostport}\r\nUpgrade: websocket\r\n"
            f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
            "Sec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode())
        head = b""
        while b"\r\n\r\n" not in head:
            chunk = self.sock.recv(1)
            if not chunk:
                raise RuntimeError("websocket handshake failed")
            head += chunk
        if b"101" not in head.split(b"\r\n", 1)[0]:
            raise RuntimeError(f"websocket refused: {head[:120]!r}")
        self.buf = b""
        self.next_id = 0

    def send(self, text: str) -> None:
        data = text.encode()
        header = bytearray([0x81])
        n = len(data)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header += struct.pack(">H", n)
        else:
            header.append(0x80 | 127)
            header += struct.pack(">Q", n)
        mask = os.urandom(4)
        header += mask
        self.sock.sendall(bytes(header) + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _read(self, n: int) -> bytes:
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise RuntimeError("websocket closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def recv(self) -> str:
        payload = b""
        while True:
            b0, b1 = self._read(2)
            fin = b0 & 0x80
            opcode = b0 & 0x0F
            n = b1 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            payload += self._read(n)
            if opcode == 0x9:  # ping
                continue
            if fin:
                return payload.decode()

    def call(self, method: str, **params):
        self.next_id += 1
        mid = self.next_id
        self.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            msg = json.loads(self.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def close(self) -> None:
        try:
            self.sock.close()
        except OSError:
            pass


def launch() -> subprocess.Popen:
    chrome = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
    if not chrome:
        raise SystemExit("no Chrome or Chromium on PATH")
    profile = tempfile.mkdtemp(prefix="fluentify-shots-")
    return subprocess.Popen(
        [
            chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            "--no-first-run", "--no-default-browser-check", "--mute-audio",
            "--disable-extensions", "--force-device-scale-factor=1",
            f"--user-data-dir={profile}", f"--remote-debugging-port={PORT}",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def target_url() -> str:
    for _ in range(80):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/list", timeout=1) as r:
                pages = [t for t in json.load(r) if t.get("type") == "page"]
            if pages:
                return pages[0]["webSocketDebuggerUrl"]
        except Exception:
            pass
        time.sleep(0.25)
    raise SystemExit("headless Chrome never opened a debugging port")


def signup(ws: WS, who) -> None:
    """Fill the app's own sign-up card and submit it."""
    name, user, email, age, password = who
    ws.call(
        "Runtime.evaluate",
        expression="""(async () => {
          const set = (id, v) => { const el = document.getElementById(id);
            if (!el) return false;
            el.value = v;
            el.dispatchEvent(new Event('input', {bubbles: true}));
            el.dispatchEvent(new Event('change', {bubbles: true}));
            return true; };
          const tab = document.querySelector('[data-authtab="signup"]');
          if (tab) tab.click();
          await new Promise(r => setTimeout(r, 250));
          set('authname', NAME); set('authuser', USER); set('authemail', EMAIL);
          set('authage', AGE);
          const pass = document.getElementById('authreveal');
          if (pass) pass.click();                      // reveal, so the field takes a value
          set('authpass', PASS); set('authpass2', PASS);
          await new Promise(r => setTimeout(r, 400));
          document.getElementById('authsubmit').click();
          return true;
        })()""".replace("NAME", json.dumps(name)).replace("USER", json.dumps(user))
        .replace("EMAIL", json.dumps(email)).replace("AGE", json.dumps(age))
        .replace("PASS", json.dumps(password)),
        awaitPromise=True,
        returnByValue=True,
    )
    deadline = time.time() + 25
    expression = (
        "(() => {const a=document.getElementById('auth');"
        " return !a || a.hidden || getComputedStyle(a).display === 'none'"
        " || a.getBoundingClientRect().height === 0;})()"
    )
    while time.time() < deadline:
        time.sleep(0.5)
        if ws.call("Runtime.evaluate", expression=expression, returnByValue=True).get("result", {}).get("value"):
            time.sleep(1.0)
            return
    raise SystemExit("the app's sign-up gate did not accept the demo account")


def wait_ready(ws: WS, timeout: float = 30.0) -> None:
    """The boot card covers the app while it loads; wait for the real navigation."""
    expression = (
        "(() => {const n=document.querySelector('nav[aria-label=\"Study panels\"]');"
        " if (!n || n.querySelectorAll('button').length < 6) return false;"
        " const b=document.getElementById('boot');"
        " if (b && getComputedStyle(b).display !== 'none' && b.getBoundingClientRect().height > 0) return false;"
        " return true;})()"
    )
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            result = ws.call("Runtime.evaluate", expression=expression, returnByValue=True)
            if result.get("result", {}).get("value"):
                time.sleep(1.0)
                return
        except RuntimeError:
            pass
        time.sleep(0.4)
    raise SystemExit("the app never finished loading")


def main() -> int:
    kids = "--kids" in sys.argv
    OUT.mkdir(parents=True, exist_ok=True)
    proc = launch()
    try:
        ws = WS(target_url())
        ws.call("Page.enable")
        ws.call("Runtime.enable")
        ws.call(
            "Emulation.setDeviceMetricsOverride",
            width=430, height=900, deviceScaleFactor=2, mobile=True,
        )
        ws.call("Page.navigate", url=APP)
        time.sleep(3.0)
        signup(ws, KIDS if kids else ADULT)
        for name, (w, h), scale, click, settle in (KIDS_SHOTS if kids else SHOTS):
            ws.call(
                "Emulation.setDeviceMetricsOverride",
                width=w, height=h, deviceScaleFactor=scale, mobile=w < 700,
            )
            ws.call("Page.navigate", url=APP)
            wait_ready(ws)
            if click:
                sel = f"[aria-label^='{click}' i]"
                ws.call(
                    "Runtime.evaluate",
                    expression=(
                        "(() => {const b=[...document.querySelectorAll('button')]"
                        f".find(x => (x.getAttribute('aria-label')||'').startsWith({json.dumps(click)}));"
                        " if (b) b.click(); return !!b;})()"
                    ),
                )
                time.sleep(settle)
            shot = ws.call("Page.captureScreenshot", format="png", captureBeyondViewport=False)
            path = OUT / f"{name}.png"
            path.write_bytes(base64.b64decode(shot["data"]))
            print(f"{path.relative_to(OUT.parent.parent.parent)}  {w}x{h}@{scale}")
        ws.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
