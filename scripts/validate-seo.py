#!/usr/bin/env python3
"""Audit internal links, HTML metadata, and the public index."""
from collections import Counter
import json
from pathlib import Path
import re
import runpy
import sys
from urllib.parse import unquote, urlsplit


def audit():
    sync = runpy.run_path(str(Path(__file__).with_name("sync-seo.py")))
    root, origin = sync["ROOT"], sync["ORIGIN"]
    parse, base_for, resolve = sync["Markup"], sync["document_base"], sync["absolute"]
    table = json.loads(sync["MAP"].read_text())["pages"]
    rules = sync["redirects"]()
    canonical = {r["route"]: r for r in table}
    aliases = {"/" + r["pageFile"]: r["route"] for r in table}
    problems = Counter()
    pending = Counter()
    documents = {file: (root / file).read_text() for file in sync["pages"]()}
    client_files = sorted((root / "clients").rglob("*.html"))
    components = sorted((root / "components").glob("*.html"))
    checked = 0
    for path in client_files:
        source = path.read_text()
        if not re.search(r'<meta\s+name="robots"\s+content="noindex\b', source, re.I):
            problems[f"{path.relative_to(root)}: 缺少客戶展示頁 noindex"] += 1

    for file, source in documents.items():
        route = sync["route_for"](file)
        record = canonical[route]
        if record.get("redirect"):
            continue
        headings = [int(tag[1]) for tag, _ in parse(source).tags if re.fullmatch(r"h[1-6]", tag)]
        if headings.count(1) != 1:
            problems[f"{file}: 應有一個 H1"] += 1
        if any(current > previous + 1 for previous, current in zip(headings, headings[1:])):
            pending[f"{file}: 標題階層需複查"] += 1
        if not record["noindex"] and not record["heroImage"]:
            pending[f"{file}: 無獨立首屏主圖，已使用指定代表圖"] += 1

    for file, source in {**documents, **{f.relative_to(root): f.read_text() for f in components}}.items():
        route = sync["route_for"](file)
        if route in rules:
            continue
        fragment = file.parts[0] == "components"
        base = origin + "/" if fragment else base_for(source, route)
        for tag, attrs in parse(source).tags:
            if tag == "img" and not fragment:
                if not attrs.get("alt") and attrs.get("role") != "presentation":
                    pending[f"{file}: 圖片缺少內容 alt ({attrs.get('src')})"] += 1
                if not attrs.get("width") or not attrs.get("height"):
                    pending[f"{file}: 圖片缺少尺寸 ({attrs.get('src')})"] += 1
            if tag == "base":
                continue
            candidates = [attrs[k] for k in ("href", "src", "poster", "data-fullsrc") if attrs.get(k)]
            candidates += [part.strip().split()[0] for part in attrs.get("srcset", "").split(",") if part.strip()]
            for raw in candidates:
                url = urlsplit(resolve(raw.replace("{{base}}", "/"), base))
                if url.netloc != urlsplit(origin).netloc or url.scheme not in {"http", "https"}:
                    continue
                pathname = unquote(url.path)
                checked += 1
                if pathname.startswith("/cdn-cgi/"):
                    continue
                if pathname in rules and tag == "a":
                    problems[f"{file}: 站內連到舊轉址 {pathname}"] += 1
                    continue
                target = canonical.get(aliases.get(pathname, pathname))
                if not target and not (root / pathname.lstrip("/")).is_file():
                    problems[f"{file}: 本機目標不存在 {pathname}"] += 1
                if not target or not url.fragment or url.fragment.startswith(":~:"):
                    continue
                target_markup = parse(documents[Path(target["pageFile"])])
                if not any(unquote(url.fragment) in {attr.get("id"), attr.get("name")} for _, attr in target_markup.tags):
                    problems[f"{file}: 找不到錨點 {pathname}#{url.fragment}"] += 1
    for label, counts in (("ERROR", problems), ("TODO", pending)):
        for message, occurrences in sorted(counts.items()):
            print(f"{label} [{occurrences}] {message}")
    print(f"{len(documents)} 份 Joyforest 頁面、{len(client_files)} 份客戶展示頁、{len(components)} 份共用元件，核對 {checked} 個站內引用")
    return bool(problems)


if __name__ == "__main__":
    sys.exit(audit())
