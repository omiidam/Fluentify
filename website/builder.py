"""Build the site, check every internal link and asset, and serve it locally."""

from __future__ import annotations

import http.server
import re
import shutil
import socketserver
import sys
from pathlib import Path

from build import ASSETS, BASE, BUILD_STAMP, DIST, LANGS, PAGES, url
from auth_pages import not_found
from content import site

PLACEHOLDER_BASE = "https://fluentify.example"
NON_INDEXED = {
    "signin", "signup", "forgot-password", "reset-password", "verify-email",
    "account", "checkout",
}


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def output_path(lang: str, slug: str) -> Path:
    prefix = DIST if lang == "en" else DIST / "fa"
    return (prefix / slug / "index.html") if slug else (prefix / "index.html")


def sitemap(base: str) -> str:
    rows = []
    for lang in LANGS:
        for slug in PAGES:
            if slug in NON_INDEXED:
                continue
            loc = f"{base}{url(slug, lang)}"
            alt = ""
            if slug not in NON_INDEXED:
                alt = (
                    f'\n    <xhtml:link rel="alternate" hreflang="en" href="{base}{url(slug, "en")}"/>'
                    f'\n    <xhtml:link rel="alternate" hreflang="fa" href="{base}{url(slug, "fa")}"/>'
                )
            rows.append(
                f"  <url>\n    <loc>{loc}</loc>{alt}\n"
                f"    <lastmod>{BUILD_STAMP}</lastmod>\n"
                f"    <changefreq>monthly</changefreq>\n"
                f"    <priority>{'1.0' if slug == '' else '0.7'}</priority>\n  </url>"
            )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(rows)
        + "\n</urlset>\n"
    )


def robots(base: str) -> str:
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /account/",
        "Disallow: /signin/",
        "Disallow: /signup/",
        "Disallow: /forgot-password/",
        "Disallow: /reset-password/",
        "Disallow: /verify-email/",
        "Disallow: /checkout/",
        "Disallow: /fa/account/",
        "Disallow: /fa/signin/",
        "Disallow: /fa/signup/",
        "Disallow: /fa/forgot-password/",
        "Disallow: /fa/reset-password/",
        "Disallow: /fa/verify-email/",
        "Disallow: /fa/checkout/",
        "",
        f"Sitemap: {base}/sitemap.xml",
    ]
    return "\n".join(lines) + "\n"


LINK_RE = re.compile(r'(?:href|src)="([^"]+)"')


def check_site() -> list[str]:
    """Every internal link and asset must resolve to a file that exists."""
    problems: list[str] = []
    for page in DIST.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        if "@@MARKER" in text or "Traceback" in text or "<<" in text:
            problems.append(f"{page.relative_to(DIST)}: unrendered placeholder")
        for raw in LINK_RE.findall(text):
            if raw.startswith(("http://", "https://", "mailto:", "#", "data:")):
                continue
            path = raw.split("#", 1)[0].split("?", 1)[0]
            if not path.startswith("/"):
                problems.append(f"{page.relative_to(DIST)}: relative link {raw}")
                continue
            target = DIST / path.lstrip("/")
            if path.endswith("/"):
                target = target / "index.html"
            elif not target.suffix:
                target = target / "index.html"
            if not target.exists():
                problems.append(f"{page.relative_to(DIST)}: missing {raw}")
    return problems


def build(page_functions: dict) -> int:
    base = BASE or PLACEHOLDER_BASE
    warning = ""
    if not BASE:
        warning = (
            "FLUENTIFY_SITE_URL is not set: canonical/Open Graph URLs and the sitemap use "
            f"{PLACEHOLDER_BASE}. Set it before publishing."
        )

    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)
    shutil.copytree(ASSETS, DIST / "assets")

    count = 0
    for lang in LANGS:
        for slug in PAGES:
            render = page_functions.get(slug)
            if render is None:
                raise SystemExit(f"no renderer for page '{slug}'")
            write(output_path(lang, slug), render(lang))
            count += 1
        write(DIST / "404.html" if lang == "en" else DIST / "fa" / "404.html", not_found(lang))
        count += 1

    # The root serves English; /fa/ is a real tree, not a rewrite.
    sitemap_xml = sitemap(base)
    write(DIST / "sitemap.xml", sitemap_xml)
    write(DIST / "robots.txt", robots(base))
    # No .nojekyll: nothing here starts with an underscore.

    problems = check_site()
    print(f"built {count} pages into {DIST.relative_to(DIST.parent)}")
    print(f"  english: /            persian: /fa/")
    print(f"  sitemap: {sitemap_xml.count(chr(60) + 'loc>')} urls")
    if warning:
        print(f"  note: {warning}")
    if problems:
        print("\nlink check failed:")
        for p in problems:
            print("  -", p)
        return 1
    print("  link check: every internal link and asset resolves")
    return 0


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):  # noqa: A003 - stdlib signature
        sys.stderr.write("  " + (fmt % args) + "\n")

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        super().end_headers()


def serve(port: int) -> None:
    handler = lambda *a, **kw: QuietHandler(*a, directory=str(DIST), **kw)  # noqa: E731
    with socketserver.TCPServer(("127.0.0.1", port), handler) as httpd:
        print(f"serving {DIST} on http://127.0.0.1:{port}/")
        httpd.serve_forever()


def build_site(page_functions: dict) -> int:
    status = build(page_functions)
    if status or "--serve" not in sys.argv:
        return status
    port = 8090
    if "--serve" in sys.argv:
        idx = sys.argv.index("--serve")
        if len(sys.argv) > idx + 1:
            port = int(sys.argv[idx + 1])
    serve(port)
    return 0
