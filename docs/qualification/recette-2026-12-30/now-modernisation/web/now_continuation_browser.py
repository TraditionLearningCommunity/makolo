"""Targeted browser test of shared Now presentation with controlled response fixtures.

These fixtures verify Web continuation semantics only; owner admission and HTTP
authorization must be qualified separately against actual Django owner routes.
"""
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[5]


def document(token="p1", coverage="partial"):
    return f"""<!doctype html><html lang="fr"><head><meta charset="utf-8"></head><body>
    <div id="now-n2-layout"><div data-now-tools hidden>
    <input data-now-search type="search"><select data-now-filter="response"></select>
    <select data-now-filter="timing"></select><p data-now-filter-status hidden></p></div>
    <main id="now-stream"></main>
    <div id="now-infinite" data-state="more" data-coverage="{coverage}" data-traversal-start="2026-12-31T12:00:00Z" data-next-token="{token}">
    <span id="now-infinite-status"></span><button data-now-continue>Afficher la suite</button></div>
    </div><script src="/static/js/now-continuation.js" defer></script>
    <script src="/static/js/now-composition.js" defer></script></body></html>"""


def batch(state, token, coverage, body=""):
    return (f'<div data-now-batch data-continuation-state="{state}" '
            f'data-next-token="{token}" data-coverage="{coverage}" data-traversal-start="2026-12-31T12:00:00Z">{body}</div>')


def item(key, label):
    return f'<article data-now-identity="{key}"><h2 data-now-search-text>{label}</h2></article>'


def run():
    js = ROOT / "static/js"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ["NOW_CHROMIUM"], headless=True)
        for name, path in (("Profile", "/me/"), ("Space", "/spaces/test/?responsibility=mandate%3Asynthetic")):
            page = browser.new_page(viewport={"width": 390, "height": 844})
            errors, seen = [], []
            page.on("pageerror", lambda e: errors.append(str(e)))
            def route(req):
                parsed = urlsplit(req.request.url)
                params = parse_qs(parsed.query)
                if parsed.path.startswith("/static/js/"):
                    return req.fulfill(status=200, content_type="application/javascript; charset=utf-8",
                                       body=(js / Path(parsed.path).name).read_text())
                token = params.get("continuation", [""])[0]
                if name == "Space":
                    assert params.get("responsibility") == ["mandate:synthetic"]
                if not token:
                    return req.fulfill(status=200, content_type="text/html; charset=utf-8", body=document())
                seen.append(token)
                pages = {
                    "p1": batch("more", "p2", "partial"),
                    "p2": batch("more", "p3", "partial", item("x", "Première situation")),
                    "p3": batch("end", "", "complete", item("x", "Situation actualisée") + item("y", "Dernière situation")),
                }
                return req.fulfill(status=200, content_type="text/html; charset=utf-8", body=pages[token])
            page.route("**/*", route)
            page.goto("http://testserver" + path)
            page.get_by_text("Vous avez tout vu.", exact=True).wait_for()
            assert seen == ["p1", "p2", "p3"], seen
            assert page.locator("[data-now-identity]").count() == 2
            assert page.get_by_text("Situation actualisée").count() == 1
            page.locator("[data-now-search]").fill("absente")
            page.get_by_text("Aucune situation ne correspond à votre recherche.").wait_for(timeout=3000)
            assert not errors, errors
            page.close()
        page = browser.new_page(viewport={"width": 390, "height": 844})
        def denied(req):
            parsed = urlsplit(req.request.url)
            if parsed.path.startswith("/static/js/"):
                return req.fulfill(status=200, content_type="application/javascript; charset=utf-8",
                                   body=(js / Path(parsed.path).name).read_text())
            token = parse_qs(parsed.query).get("continuation", [""])[0]
            if not token:
                return req.fulfill(content_type="text/html; charset=utf-8", body=document().replace(
                    '<main id="now-stream"></main>', '<main id="now-stream">' + item("private", "Situation locale") + '</main>'))
            return req.fulfill(status=403, body="Access unavailable")
        page.route("**/*", denied)
        page.goto("http://testserver/spaces/test/")
        page.get_by_text("Ce contexte n’est plus accessible.").wait_for()
        assert page.locator("[data-now-identity]").count() == 0
        assert page.get_by_text("Vous avez tout vu.", exact=True).count() == 0
        browser.close()
    print("3 browser continuation scenarios PASS (controlled responses, not owner HTTP qualification)")

if __name__ == "__main__":
    run()
