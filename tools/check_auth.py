#!/usr/bin/env python3
"""The account gate and the certificate.

Two things matter here and they are the two a reviewer would ask about:

  * the session really is seven days from the last use, not from sign-in, and
    the boundary is exclusive - day seven plus one second is a lock, not a
    grace period;
  * the certificate says what it is. It names a level, counts nothing it did
    not do, and never claims to be an examination.

The section is TypeScript now (web/app/src/account), so the wiring is read
from those sources and from the markup the page still carries. The arithmetic
and the certificate text are exercised by web/app/test/account.test.ts; this
check runs it when bun is installed and otherwise proves that the cases are
still in the file, because CI ships no bun.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEBAPP = ROOT / "webapp.py"
MAIN = ROOT / "android/app/src/main/java/app/fluentify/MainActivity.kt"
ACCOUNT = ROOT / "web" / "app" / "src" / "account"
APP = ROOT / "web" / "app"
TEST = APP / "test" / "account.test.ts"

problems: list[str] = []


def check(ok: bool, what: str) -> bool:
    if not ok:
        problems.append(what)
    return ok


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def check_wiring() -> None:
    src = read(WEBAPP)
    auth = read(ACCOUNT / "Auth.ts")
    exp = read(ACCOUNT / "Experience.ts")
    cert = read(ACCOUNT / "Cert.ts")
    mount = read(ACCOUNT / "mount.ts")
    section = auth + exp + cert + mount
    check(section.strip() != "", "the account section has no TypeScript sources")

    # The markup the page still carries: the gate, its panels and the sheet.
    for needle, what in (
        ('id="auth"', "there is no sign-in overlay"),
        ('id="authform"', "the sign-in form is missing"),
        ('id="authname"', "there is nowhere to collect the full name"),
        ('id="authemail"', "sign-up does not ask for an email"),
        ('data-secret="1"', "the password field is not marked as secret"),
        ('data-authtab="signin"', "no sign-in tab"),
        ('data-authtab="signup"', "no create-account tab"),
        ('id="resetopen"', "sign-in offers no way to recover a forgotten password"),
        ('id="authreset"', "there is no recovery panel"),
        ('id="resetsubmit"', "the recovery panel has no submit"),
        ('id="resetback"', "recovery has no way back to sign-in"),
        ('id="authexpired"', "an expired session has no message"),
        ('id="cert"', "there is no certificate view"),
        ('data-cert="pdf"', "the certificate has no download control"),
        ('id="actoggle"', "there is no way to reach the account"),
        ("acpanel: 'actoggle'", "the account panel is not registered"),
        ("@media print", "the certificate has no print rules"),
        ("body > *:not(.certwrap)", "printing would include the whole app"),
    ):
        check(needle in src, what)

    # The engine itself, in the typescript that ships.
    for needle, what in (
        ("const DAYS = 7;", "the session is not seven days"),
        ("const MIN_PASS = 8", "the minimum is not eight characters"),
        ("const SPECIAL = '@#$%!';", "the symbol set is not the stated default"),
        ("'PBKDF2'", "the password is not stretched"),
        ("iterations", "the password hash has no iteration count"),
        ("fluentify.auth.account", "no credential is stored"),
        ("fluentify.auth.session", "no session is stored"),
        ("session.seen = now", "the session clock does not follow the last use"),
        ("known.indexOf(typedMail)", "recovery accepts any address instead of the one on the account"),
        ("passwordProblems", "recovery does not run the password rule the gate enforces"),
        ("['paste', 'cut', 'copy', 'drop', 'dragover', 'contextmenu']",
         "the password field accepts paste, cut, copy or the context menu"),
        ("e.preventDefault()", "the password field binder refuses nothing"),
    ):
        check(needle in auth, what)
    check(re.search(r"account = \{name, user, email,", auth) is not None,
          "the email is collected but never stored with the account")

    # The recorded band: one line, in one place, so the gate, the sign-up form
    # and an older account cannot disagree about where the line is.
    check("const KIDS_UNDER = 15;" in exp, "the kids line is not fifteen")
    check("kidsUnder" in exp, "the band does not expose where the line is")

    # The certificate's own promises.
    check("brand/signature.png" in cert, "the sheet carries no signature")
    check("Ghazal Poortaghi" in cert and "Head of Fluentify" in cert,
          "the sheet prints no name and office under the signature")
    check("ports.androidPrint()" in cert,
          "the certificate does not ask Android to print")
    check("window.AndroidPrint" in src, "the page never hands Android's print bridge over")
    check("certfootnote" not in src + cert,
          "the certificate has a foot line under the signatures again")
    check("not a certified examination" not in src + cert,
          "the disclaimed foot line is back")
    check("visualViewport" not in cert, "the sheet reads the viewport it never uses")

    # The bridges the page's own modules call, installed by the mount.
    check("w.Auth = auth;" in mount, "window.Auth is never installed")
    check("w.Experience = experience;" in mount, "window.Experience is never installed")
    check("w.Cert = cert;" in mount, "window.Cert is never installed")
    check("cert.bind();" in mount, "the certificate is never wired")
    check("auth.init();" in mount, "the gate is never started")
    check("window.FluentifyPorts?.account" in read(APP / "src" / "main.tsx"),
          "the bundle never mounts the account section")

    # The report's certificate button and the result's paper size live in the
    # TypeScript level check.
    level_src = read(ROOT / "web" / "app" / "src" / "level" / "Level.ts")
    check('data-act="certificate"' in level_src, "the report offers no certificate")
    check("paper: paperSize" in level_src,
          "the result does not record the size of the paper")

    kt = read(MAIN)
    check("PrintBridge" in kt and '"AndroidPrint"' in kt,
          "MainActivity has no print bridge")
    check("createPrintDocumentAdapter" in kt,
          "the Android bridge does not use the WebView print adapter")

    # Nothing in the gate may reach the network: there is no server holding an
    # account, so a request would be a promise the app cannot keep.
    check("fetch(" not in auth and "XMLHttpRequest" not in auth,
          "the account gate talks to a network")


# What the harness has to cover: the session clock, the sign-up rules, the
# blocklist, the meter, recovery and the certificate. CI has no bun, so the
# cases are named here and run below only when bun is installed.
CASES = (
    ("a fresh session has seven days left", "the session clock is not exercised"),
    ("the seventh day exactly closes the session", "the exclusive boundary is not exercised"),
    ("seven days and a second locks it", "the lock at the boundary is not exercised"),
    ("a clock that went backwards cannot extend it", "the backwards clock is not exercised"),
    ("a full sign-up is accepted", "the sign-up path is not exercised"),
    ("a username with symbols is refused", "the username rule is not exercised"),
    ("the four stated characteristics", "the password rules are not exercised"),
    ("a Persian password passes once it carries a number and a symbol",
     "the Persian password path is not exercised"),
    ("sign-up asks for an email", "the email rule is not exercised"),
    ("leet substitutions do not launder a common password",
     "the blocklist is not exercised"),
    ("all four rules light the whole meter", "the meter is not exercised"),
    ("recovery runs the blocklist too", "recovery is not exercised"),
    ("the certificate id has the printed shape", "the certificate id is not exercised"),
    ("the same result keeps its serial", "the serial is not exercised"),
    ("a name is escaped on the certificate", "the certificate's escaping is not exercised"),
    ("the sheet prints no counts or durations of its own",
     "the certificate's foot line is back"),
)


def check_engine() -> None:
    harness = read(TEST)
    check(harness.strip() != "", "the account harness is missing (web/app/test/account.test.ts)")
    for needle, what in CASES:
        check(needle in harness, what)

    if not shutil.which("bun"):
        print("SKIP  bun is not installed - the account harness was read, not run")
        return

    proc = subprocess.run(["bun", "test", str(TEST)], cwd=APP,
                          capture_output=True, text=True)
    if proc.returncode != 0:
        problems.append("the account harness failed:\n" + (proc.stdout + proc.stderr).strip())
        return
    print(proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else "  ok  the account harness")


def main() -> int:
    check_wiring()
    check_engine()

    if problems:
        for p in problems:
            print("FAIL  " + p)
        print(f"\n{len(problems)} problem(s) with the account gate")
        return 1

    print("PASS  seven-day sliding session, local credential, certificate with limits")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
