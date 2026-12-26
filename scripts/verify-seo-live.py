#!/usr/bin/env python3
"""Check production SEO and public media without a browser session."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import sys
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import build_opener, HTTPRedirectHandler, Request
from xml.etree import ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "seo-map.json").read_text())
ORIGIN = CONFIG["site"]["origin"]


class Head(HTMLParser):
    def __init__(self, body):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.canonical = None
        self.feed(body.partition("</head>")[0])

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            self.meta[attrs.get("name") or attrs.get("property")] = attrs.get("content")
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonical = attrs.get("href")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(url, agent="Joyforest SEO verification"):
    request = Request(url, headers={"User-Agent": agent, "Cache-Control": "no-cache"})
    try:
        response = build_opener(NoRedirect()).open(request, timeout=15)
    except HTTPError as error:
        response = error
    with response:
        return response.code, response.headers, response.read()


def check(task):
    kind, url, expected = task
    try:
        status, headers, content = fetch(url)
        if kind == "page":
            if status != 200:
                return f"{url}: HTTP {status}"
            head = Head(content.decode("utf-8"))
            for key, value in {
                "description": expected["description"], "og:url": expected["canonical"],
                "og:image": expected["ogImage"], "twitter:image": expected["ogImage"],
                "twitter:card": "summary_large_image",
            }.items():
                if head.meta.get(key) != value:
                    return f"{url}: {key} differs"
            if head.canonical != expected["canonical"]:
                return f"{url}: canonical differs"
            for key in ("og:title", "og:description", "robots"):
                if not head.meta.get(key):
                    return f"{url}: missing {key}"
        elif kind == "image":
            if status != 200 or not headers.get("Content-Type", "").startswith("image/jpeg"):
                return f"{url}: HTTP {status} / {headers.get('Content-Type')}"
            if sha256(content).digest() != sha256(expected.read_bytes()).digest():
                return f"{url}: image differs from the verified asset"
        elif kind == "redirect":
            target = urljoin(url, headers.get("Location", ""))
            if status not in {301, 308} or target != expected:
                return f"{url}: HTTP {status}, Location {target}"
        elif kind == "404":
            if status != 404 or "noindex" not in Head(content.decode("utf-8")).meta.get("robots", ""):
                return f"{url}: expected 404 with noindex, got {status}"
        elif kind == "sitemap":
            urls = {entry.text for entry in ET.fromstring(content).findall(".//{*}loc")}
            if status != 200 or urls != expected:
                return f"{url}: HTTP {status}, sitemap contents differ"
        elif kind == "text":
            if status != 200 or expected not in content.decode("utf-8"):
                return f"{url}: HTTP {status}, expected text missing"
        elif kind == "status" and status != expected:
            return f"{url}: expected HTTP {expected}, got {status}"
    except Exception as error:
        return f"{url}: {error}"
    return None


def main():
    pages = [row for row in CONFIG["pages"] if not row["noindex"]]
    tasks = [("page", row["canonical"], row) for row in pages]
    for row in CONFIG["pages"]:
        url = row["ogImage"]
        tasks.append(("image", url, ROOT / url.removeprefix(ORIGIN + "/")))
        if "redirect" in row:
            tasks.append(("redirect", ORIGIN + row["route"], ORIGIN + row["redirect"]))
    tasks += [
        ("404", ORIGIN + "/seo-validation-path-that-does-not-exist", None),
        ("sitemap", ORIGIN + "/sitemap.xml", {row["canonical"] for row in pages}),
        ("text", ORIGIN + "/robots.txt", "Sitemap: " + ORIGIN + "/sitemap.xml"),
        ("text", ORIGIN + "/llms.txt", "https://line.me/R/ti/p/@281uducw"),
        ("text", ORIGIN + "/components/cta-global.html", "https://line.me/R/ti/p/@281uducw"),
        ("text", ORIGIN + "/pages/baby-grab", "森林週歲護照"),
        ("status", ORIGIN + "/favicon.ico", 200),
        ("status", ORIGIN + "/manifest.webmanifest", 200),
        ("redirect", "http://joyforest.tw/", ORIGIN + "/"),
        ("redirect", "https://www.joyforest.tw/", ORIGIN + "/"),
    ]
    with ThreadPoolExecutor(max_workers=6) as executor:
        failures = [result for result in executor.map(check, tasks) if result]
    for failure in failures:
        print(failure)
    print(f"{len(tasks) - len(failures)}/{len(tasks)} 個正式網址檢查通過")
    return bool(failures)


if __name__ == "__main__":
    sys.exit(main())
