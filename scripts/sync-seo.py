#!/usr/bin/env python3
"""Synchronize and validate metadata for the static joyforest.tw site."""
import argparse
from collections import defaultdict
from hashlib import sha256
from html import escape
from html.parser import HTMLParser
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.parse import unquote, urljoin, urlsplit
from xml.etree import ElementTree as ET

from PIL import Image, ImageOps


ROOT = Path(__file__).resolve().parents[1]
MAP = ROOT / "seo-map.json"
SITE = json.loads(MAP.read_text())["site"]
ORIGIN = SITE["origin"]
BRAND = SITE["brandName"]
THEME = SITE["themeColor"]
OPTIMIZED_IMAGES = {
    "/assets/images/night/forest-night-light-relax.jpg": "/assets/images/night/forest-night-light-relax.webp",
    "/assets/images/party/joyforest-family-party-01.jpg": "/assets/images/party/joyforest-family-party-01.webp",
}
CONTEXT = "https://schema.org"
HEAD = re.compile(r"(<head\b[^>]*>)(.*?)(</head>)", re.I | re.S)
TAGS = re.compile(r"<(?:meta|link|img|source|a|script)\b(?:\"[^\"]*\"|'[^']*'|[^'\">])*>", re.I)
LD = re.compile(r"<script\b[^>]*type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>", re.I | re.S)
FAQ_SECTION = re.compile(r"<section\b[^>]*>.*?</section>", re.I | re.S)
FAQ_PAIR = re.compile(r"<h3\b[^>]*>(.*?)</h3>\s*<p\b[^>]*>(.*?)</p>", re.I | re.S)


class Markup(HTMLParser):
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.tags = []
        self.text = []
        self.feed(text)

    def handle_starttag(self, name, attrs):
        self.tags.append((name, dict(attrs)))

    def handle_data(self, data):
        self.text.append(data)


def plain(text):
    return " ".join("".join(Markup(text).text).split())


def route_for(file):
    if file.name == "index.html":
        parent = file.parent.as_posix()
        return "/" if parent == "." else f"/{parent}/"
    return f"/{file.with_suffix('').as_posix()}"


def pages():
    return [Path("index.html"), Path("404.html"), *sorted(
        path.relative_to(ROOT) for directory in ("pages", "seo", "stories", "reviews")
        for path in (ROOT / directory).rglob("*.html")
    )]


def absolute(raw, base):
    return urljoin(base, raw) if raw else ""


def local(url):
    parsed = urlsplit(url)
    if parsed.hostname not in {None, "joyforest.tw", "www.joyforest.tw"} or parsed.scheme not in {"", "http", "https"}:
        return None
    return ROOT / unquote(parsed.path).lstrip("/")


def document_base(source, route):
    base = re.search(r"<base\s+href=[\"']([^\"']+)", source, re.I)
    return absolute(base[1], ORIGIN + route) if base else ORIGIN + route


def optimized(raw, base):
    parsed = urlsplit(absolute(raw, base))
    if parsed.netloc == urlsplit(ORIGIN).netloc and parsed.path in OPTIMIZED_IMAGES:
        return ORIGIN + OPTIMIZED_IMAGES[parsed.path]
    return raw


def redirects():
    return {
        row[0]: row[1]
        for line in (ROOT / "_redirects").read_text().splitlines()
        if (row := line.split()) and not row[0].startswith("#") and row[-1] == "301"
    }


def meta_line(key, value):
    kind = "property" if key.startswith("og:") else "name"
    return f'<meta {kind}="{key}" content="{escape(str(value), quote=True)}" />'


def schema_line(node):
    data = json.dumps(node, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return f'<script type="application/ld+json">{data}</script>'


def schema_nodes(head):
    for match in LD.finditer(head):
        node = json.loads(match[1])
        yield from node if isinstance(node, list) else node.get("@graph", [node])


def faq_questions(body):
    for section in FAQ_SECTION.findall(body):
        heading = re.search(r"<h2\b[^>]*>(.*?)</h2>", section, re.I | re.S)
        if not heading or not re.search(r"常見問題|Q\s*&\s*A|FAQ", plain(heading[1]), re.I):
            continue
        for q, a in FAQ_PAIR.findall(section):
            yield {
                "@type": "Question", "name": re.sub(r"^Q\s*[:：]\s*", "", plain(q)),
                "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"^A\s*[:：]\s*", "", plain(a))},
            }


def first_hero(body, base):
    match = re.search(r'<(?:section|header)\b[^>]*class=["\'][^"\']*\bhero\b[^"\']*["\'][^>]*>.*?</(?:section|header)>', body, re.I | re.S)
    if not match:
        return "", ""
    for tag, attrs in Markup(match[0]).tags:
        if tag in {"img", "video"}:
            source = attrs.get("poster" if tag == "video" else "src")
            if source:
                return absolute(optimized(source, base), base), attrs.get("alt") or attrs.get("title", "")
    return "", ""


def save(path, data, check):
    old = path.read_bytes() if path.is_file() else None
    if old == data:
        return
    if check:
        raise ValueError(f"out of sync: {path.relative_to(ROOT)}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def social_card(source, route, contain, check):
    with Image.open(source) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
    if not contain:
        width, height = image.size
        ratio = 1200 / 630
        crop_w, crop_h = min(width, round(height * ratio)), min(height, round(width / ratio))
        left, top = (width - crop_w) // 2, (height - crop_h) // 2
        image = image.crop((left, top, left + crop_w, top + crop_h))
    image.thumbnail((1200, 630), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (1200, 630), "#f8f4eb" if contain else THEME)
    canvas.paste(image, ((1200 - image.width) // 2, (630 - image.height) // 2))
    slug = route.strip("/").replace("/", "-") or "home"
    signature = sha256(canvas.tobytes()).hexdigest()[:12]
    path = ROOT / "assets/images/og" / f"{slug}-social-{signature}.jpg"
    if not path.is_file():
        output = BytesIO()
        canvas.save(output, "JPEG", quality=84, optimize=True, progressive=True)
        save(path, output.getvalue(), check)
    return inspect_social(path)


def inspect_social(path):
    with Image.open(path) as jpeg:
        if jpeg.size != (1200, 630) or jpeg.format != "JPEG":
            raise ValueError(f"unexpected social image format or size: {path}")
        pixels = sha256(jpeg.convert("RGB").tobytes()).hexdigest()
    return ORIGIN + "/" + path.relative_to(ROOT).as_posix(), pixels


def sync_head(head, route, canonical, title, description, social, image_alt, body, anchor, noindex, redirect):
    tags = Markup(head).tags
    meta = {a.get("name", a.get("property")): a.get("content") for name, a in tags if name == "meta"}
    article = not noindex and (route.startswith("/seo/") or (route.startswith("/stories/") and route != "/stories/"))
    share_title = (meta.get("og:title") or title) if not noindex else title
    share_desc = (meta.get("og:description") or description) if not noindex else description
    robots = "noindex, nofollow" if route == "/404" else "noindex, follow" if noindex else SITE["defaultRobots"]
    fields = {
        "description": description, "robots": robots, "googlebot": robots, "bingbot": robots,
        "theme-color": THEME,
        "og:type": "article" if article else "website", "og:locale": SITE["ogLocale"],
        "og:site_name": BRAND, "og:url": canonical or ORIGIN + route,
        "og:title": share_title, "og:description": share_desc,
        "og:image": social, "og:image:secure_url": social, "og:image:type": "image/jpeg",
        "og:image:width": 1200, "og:image:height": 630, "og:image:alt": image_alt,
        "twitter:card": "summary_large_image", "twitter:title": share_title,
        "twitter:description": share_desc, "twitter:image": social, "twitter:image:alt": image_alt,
    }
    icon_links = {
        'rel="icon" href="/favicon.ico" sizes="any"',
        'rel="icon" type="image/svg+xml" href="/assets/images/favicon.svg"',
        'rel="apple-touch-icon" href="/apple-touch-icon.png"',
        'rel="manifest" href="/manifest.webmanifest"',
        f'rel="sitemap" type="application/xml" href="{ORIGIN}/sitemap.xml"',
    }
    nodes = list(schema_nodes(head))
    head = LD.sub("", head)
    head = re.sub(r"<title\b[^>]*>.*?</title>", "", head, flags=re.I | re.S)
    head = re.sub(r"\s*<!-- TODO\(analytics\).*?-->", "", head, flags=re.S)

    def strip_managed(match):
        tag, attrs = Markup(match[0]).tags[0]
        if tag == "meta" and (attrs.get("name", attrs.get("property")) in fields
                              or redirect and attrs.get("http-equiv", "").lower() == "refresh"):
            return ""
        if tag == "link" and attrs.get("rel") in {"canonical", "icon", "apple-touch-icon", "manifest", "sitemap"}:
            return ""
        return match[0]

    head = TAGS.sub(strip_managed, head)
    head = "\n".join(line.rstrip() for line in head.splitlines() if line.strip())
    if head:
        head = "\n" + head
    lines = [f"<title>{escape(title)}</title>"]
    lines.extend(meta_line(key, val) for key, val in fields.items())
    if canonical:
        lines.append(f'<link rel="canonical" href="{escape(canonical, quote=True)}" />')
    lines.extend(f"<link {attrs} />" for attrs in sorted(icon_links))
    nodes = [node for node in nodes if node.get("@type") not in {"WebPage", "BreadcrumbList", "FAQPage", "ImageObject"}]
    if redirect:
        nodes = []
    elif not noindex:
        for node in nodes:
            if node.get("@type") == "Article":
                node["image"] = social
                node["mainEntityOfPage"] = canonical
    if not redirect:
        web_page = {"@context": CONTEXT, "@type": "WebPage", "name": title,
                    "description": description, "inLanguage": SITE["locale"]}
        if canonical:
            web_page.update(url=canonical, primaryImageOfPage={"@type": "ImageObject", "url": social})
        nodes.append(web_page)
    if not noindex and route != "/":
        crumbs = [("首頁", ORIGIN + "/")]
        if article and route.startswith("/stories/"):
            crumbs.append(("森林故事", ORIGIN + "/pages/stories"))
        crumbs.append((anchor or title, canonical))
        nodes.append({"@context": CONTEXT, "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": i, "name": name, "item": link}
            for i, (name, link) in enumerate(crumbs, 1)
        ]})
    if not noindex and (questions := list(faq_questions(body))):
        nodes.append({"@context": CONTEXT, "@type": "FAQPage", "mainEntity": questions})
    if not noindex and (article or route in {"/pages/baby-grab", "/pages/birthday-party", "/pages/pet-party",
                                               "/pages/forest-wedding", "/pages/proposal", "/pages/stories"}):
        nodes.append({"@context": CONTEXT, "@type": "ImageObject", "contentUrl": social,
                      "name": image_alt, "width": 1200, "height": 630, "representativeOfPage": True})
    lines.extend(schema_line(node) for node in nodes)
    lines.append("<!-- TODO(analytics) 經確認追蹤平台、識別碼與同意設計後再載入。 -->")
    return head + "\n" + "\n".join(f"  {line}" for line in lines) + "\n", nodes


def set_attr(tag, key, value):
    new = f'{key}="{escape(str(value), quote=True)}"'
    pattern = re.compile(rf'(?<![\w:-]){re.escape(key)}\s*=\s*(?:"[^"]*"|\'[^\']*\'|[^\s>]+)', re.I)
    if pattern.search(tag):
        return pattern.sub(lambda _: new, tag, count=1)
    return re.sub(r"\s*(/?>)$", lambda match: f" {new}{' /' if match[1] == '/>' else ''}>", tag)


def update_body(body, base, hero, direct):
    chosen = False

    def update(match):
        nonlocal chosen
        original = match[0]
        tag, attrs = Markup(original).tags[0]
        if tag == "img":
            raw = attrs.get("src", "")
            replacement = optimized(raw, base)
            if replacement != raw:
                original = set_attr(original, "src", urlsplit(replacement).path)
            source = absolute(replacement, base)
            image = local(source)
            if not image or not image.is_file() or image.suffix.lower() == ".svg":
                return original
            with Image.open(image) as opened:
                width, height = opened.size
            is_hero = source == hero and not chosen
            chosen |= is_hero
            for key, val in {"width": width, "height": height, "decoding": "async"}.items():
                if attrs.get(key) != str(val):
                    original = set_attr(original, key, val)
            if attrs.get("alt") and not attrs.get("title"):
                original = set_attr(original, "title", attrs["alt"])
            if is_hero:
                original = re.sub(r'\s+loading=["\']lazy["\']', "", original)
                if attrs.get("fetchpriority") != "high":
                    original = set_attr(original, "fetchpriority", "high")
            elif not attrs.get("loading") and attrs.get("fetchpriority") != "high":
                original = set_attr(original, "loading", "lazy")
        if tag == "a" and (raw := attrs.get("href")) and not raw.startswith(("#", "mailto:", "tel:", "javascript:", "//")):
            resolved = urlsplit(absolute(raw, base))
            if resolved.hostname in {"joyforest.tw", "www.joyforest.tw"} and resolved.path in direct:
                target = direct[resolved.path]
                if resolved.fragment and "#" in target:
                    target = target.split("#")[0]
                if resolved.query or resolved.fragment:
                    pathname, _, default_fragment = target.partition("#")
                    fragment = resolved.fragment or default_fragment
                    target = pathname + (f"?{resolved.query}" if resolved.query else "") + (f"#{fragment}" if fragment else "")
                return set_attr(original, "href", target)
        return original

    return TAGS.sub(update, body)


def redirect_body(title, destination):
    # The Pages rule sends a 301. This HTML is still useful under plain local hosting.
    return (
        '\n<body><main class="container section">'
        f'<h1>{escape(title.split("｜")[0])}</h1>'
        f'<p><a href="{escape(destination, quote=True)}">前往目前頁面</a></p>'
        '</main></body>\n</html>\n'
    )


def synchronize(check):
    config = json.loads((ROOT / "seo-overrides.json").read_text())
    rules = redirects()
    direct = dict(rules)
    for file in pages():
        route = route_for(file)
        if route in rules:
            direct["/" + file.as_posix()] = rules[route]
        else:
            direct["/" + file.as_posix()] = route
            if not route.endswith("/"):
                direct[route + "/"] = route
    records = []
    errors = []
    pixel_groups = defaultdict(list)
    for file in pages():
        path = ROOT / file
        source = path.read_text()
        route = route_for(file)
        head = HEAD.search(source)
        body = source[head.end():]
        title = plain(re.search(r"<title\b[^>]*>(.*?)</title>", head[2], re.I | re.S)[1])
        tags = Markup(head[2]).tags
        meta = {a.get("name", a.get("property")): a.get("content") for t, a in tags if t == "meta"}
        override = config.get(route, {})
        dest = rules.get(route)
        noindex = bool(dest or route == "/404" or override.get("noindex", "noindex" in meta.get("robots", "")))
        canonical = "" if route == "/404" else ORIGIN + (dest.split("#")[0] if dest else override.get("canonical", route))
        title = override.get("title", title)
        if not title.endswith(BRAND):
            title = title.removesuffix("｜Joyforest") + f"｜{BRAND}"
        description = override.get("description", meta.get("description"))
        base = document_base(source, route)
        hero, hero_alt = first_hero(body, base)
        if override.get("heroImage"):
            hero = absolute(override["heroImage"], ORIGIN)
        og_source = absolute(override.get("ogImage") or override.get("ogSource"), ORIGIN) or hero
        if not og_source or not description or not (asset := local(og_source)) or not asset.is_file():
            raise ValueError(f"{file}: configure page description and a local OG source")
        if dest:
            hero = ""
        if override.get("ogImage"):
            social, pixels = inspect_social(asset)
        else:
            social, pixels = social_card(asset, route, override.get("contain", False), check)
        pixel_groups[pixels].append(route)
        image_alt = override.get("ogAlt") or (hero_alt if og_source == hero and hero_alt else title.split("｜")[0] + "｜分享預覽")
        h1 = re.search(r"<h1\b[^>]*>(.*?)</h1>", body, re.I | re.S)
        new_head, nodes = sync_head(head[2], route, canonical, title,
                                    description, social, image_alt, body,
                                    plain(h1[1]) if h1 else "", noindex, dest)
        new_body = body if dest else update_body(body, base, hero, direct)
        if not dest and base != ORIGIN + route:
            new_body = re.sub(
                r'''(\bhref=["'])(#[^"']+)(["'])''',
                lambda match: match[1] + route + match[2] + match[3],
                new_body,
            )
        if dest and not h1:
            new_body = redirect_body(title, dest)
        html = source[:head.start()] + head[1] + new_head + head[3] + new_body
        save(path, html.encode(), check)
        records.append({"pageFile": file.as_posix(), "route": route, "title": title,
                        "description": description, "canonical": canonical, "heroImage": hero,
                        "ogImage": social, "ogSource": og_source,
                        "schemaType": sorted({node["@type"] for node in nodes}),
                        "noindex": noindex, **({"redirect": dest} if dest else {})})

    for key in ("title", "description", "canonical", "ogImage"):
        groups = defaultdict(list)
        for page in records:
            if key != "canonical" or not page["noindex"]:
                groups[page[key]].append(page["route"])
        errors.extend(f"duplicate {key}: {', '.join(items)}" for items in groups.values() if len(items) > 1)
    errors.extend("duplicate social image pixels: " + ", ".join(items)
                  for items in pixel_groups.values() if len(items) > 1)
    if errors:
        raise ValueError("\n".join(errors))

    result = {"site": SITE, "pages": records, "maintenance": "See SEO_MAINTENANCE.md"}
    save(MAP, (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode(), check)
    urls = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
    for page in sorted(records, key=lambda record: record["route"]):
        if not page["noindex"]:
            ET.SubElement(ET.SubElement(urls, "url"), "loc").text = page["canonical"]
    ET.indent(urls, space="  ")
    save(ROOT / "sitemap.xml", ET.tostring(urls, encoding="UTF-8", xml_declaration=True) + b"\n", check)
    print(f'{len(records)} 頁，{sum(not page["noindex"] for page in records)} 筆 Sitemap，{len(pixel_groups)} 張不同的分享圖')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify generated output without editing files")
    synchronize(parser.parse_args().check)
