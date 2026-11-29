#!/usr/bin/env python3
import argparse
import csv
import html
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

REQUIRED = [
    "slug", "keyword", "title", "meta_description", "h1",
    "content", "category", "source_name", "source_url",
    "verified_date", "last_updated"
]

def clean(value):
    return (value or "").strip()

def esc(value):
    return html.escape(clean(value), quote=True)

def valid_slug(value):
    return bool(re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", value))

def valid_date(value, field, slug):
    if not value:
        return
    try:
        date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"{slug}: invalid {field}: {value}")

def safe_url(value):
    if not value:
        return ""
    parsed = urlparse(value)
    return value if parsed.scheme == "https" and parsed.netloc else ""

def load_rows(path):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = [x for x in REQUIRED if x not in (reader.fieldnames or [])]
        if missing:
            raise ValueError("Missing CSV columns: " + ", ".join(missing))
        rows = list(reader)

    if not rows:
        raise ValueError("CSV has headers but no data rows.")

    for r in rows:
        r["slug"] = re.sub(r"-+", "-", clean(r.get("slug"))).strip("-")

    slugs = [clean(r.get("slug")) for r in rows]
    duplicates = [s for s, n in Counter(slugs).items() if n > 1]
    if duplicates:
        raise ValueError("Duplicate slugs: " + ", ".join(duplicates[:20]))

    keywords = [clean(r.get("keyword")).casefold() for r in rows]
    duplicate_keywords = [
        k for k, n in Counter(keywords).items() if k and n > 1
    ]
    if duplicate_keywords:
        print("WARNING: repeated keywords:", len(duplicate_keywords))

    for r in rows:
        slug = clean(r.get("slug"))
        if not valid_slug(slug):
            raise ValueError(f"Invalid slug: {slug}")
        for field in ("keyword", "title", "meta_description", "h1", "content"):
            if not clean(r.get(field)):
                raise ValueError(f"{slug}: empty required value: {field}")
        if len(clean(r["title"])) > 70:
            print(f"WARNING: long SEO title: {slug}")
        if len(clean(r["meta_description"])) > 170:
            print(f"WARNING: long meta description: {slug}")
        valid_date(clean(r.get("verified_date")), "verified_date", slug)
        valid_date(clean(r.get("last_updated")), "last_updated", slug)

    return rows

def page_html(row, site_url, all_slugs, year):
    slug = clean(row["slug"])
    canonical = f"{site_url}/{slug}/"
    title = esc(row["title"])
    description = esc(row["meta_description"])
    h1 = esc(row["h1"])
    keyword = esc(row["keyword"])

    paragraphs = [
        f"<p>{esc(p)}</p>"
        for p in clean(row["content"]).splitlines() if p.strip()
    ]

    source_url = safe_url(clean(row.get("source_url")))
    source = ""
    if source_url:
        source = (
            '<section><h2>Source</h2><p>'
            f'<a rel="nofollow noopener" href="{esc(source_url)}">'
            f'{esc(row.get("source_name"))}</a></p></section>'
        )

    faq_html = []
    for i in range(1, 6):
        q = clean(row.get(f"faq{i}_q"))
        a = clean(row.get(f"faq{i}_a"))
        if q and a:
            faq_html.append(
                f"<section><h2>{esc(q)}</h2><p>{esc(a)}</p></section>"
            )

    related = []
    for item in clean(row.get("related_slugs")).split("|"):
        item = item.strip()
        if item in all_slugs and item != slug:
            related.append(
                f'<li><a href="/{esc(item)}/">{esc(item.replace("-", " ").title())}</a></li>'
            )
    related_html = (
        "<section><h2>Related pages</h2><ul>" +
        "".join(related[:20]) + "</ul></section>"
    ) if related else ""

    last_updated = clean(row.get("last_updated")) or "Not specified"
    verified = clean(row.get("verified_date")) or "Not specified"

    article_schema = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": clean(row["title"]),
        "dateModified": clean(row.get("last_updated")) or None,
        "mainEntityOfPage": canonical
    }

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{description}">
<meta name="robots" content="index,follow">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="article">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{esc(canonical)}">
<script type="application/ld+json">{json.dumps(article_schema, ensure_ascii=False)}</script>
<style>
*{{box-sizing:border-box}}body{{margin:0;font:17px/1.7 system-ui,sans-serif;color:#202b27;background:#f7faf8}}
header,main,footer{{max-width:900px;margin:auto;padding:22px}}
header{{background:#e5f4eb}}main{{background:white;min-height:75vh}}
h1{{line-height:1.2;color:#174c35}}a{{color:#087b50}}
.meta,footer{{font-size:14px;color:#58665f}}section{{margin-top:28px}}
</style>
</head>
<body>
<header><a href="/">Home</a> / {esc(row.get("category"))}</header>
<main>
<article>
<h1>{h1}</h1>
<p class="meta">Topic: {keyword}</p>
{''.join(paragraphs)}
{source}
{''.join(faq_html)}
{related_html}
</article>
</main>
<footer>
<p>Last Updated: {esc(last_updated)} | Source checked: {esc(verified)}</p>
<p>Copyright &copy; {year}. All rights reserved.</p>
</footer>
</body>
</html>"""

def main():
    parser = argparse.ArgumentParser(description="Universal CSV to SEO website generator")
    parser.add_argument("--input", default="datasets/food/data.csv")
    parser.add_argument("--output", default="output/site")
    parser.add_argument("--site-url", default="https://example.pages.dev")
    parser.add_argument("--site-title", default="Food Nutrition & Calorie Database")
    parser.add_argument("--site-description", default="Explore food nutrition information and reference pages.")
    args = parser.parse_args()

    site_url = args.site_url.rstrip("/")
    if not site_url.startswith("https://"):
        raise ValueError("--site-url must use HTTPS")

    source = Path(args.input)
    output = Path(args.output)
    rows = load_rows(source)
    slugs = {clean(r["slug"]) for r in rows}
    year = date.today().year

    output.mkdir(parents=True, exist_ok=True)
    sitemap_entries = []

    for row in rows:
        slug = clean(row["slug"])
        folder = output / slug
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(
            page_html(row, site_url, slugs, year), encoding="utf-8"
        )
        modified = clean(row.get("last_updated"))
        lastmod = f"<lastmod>{modified}</lastmod>" if modified else ""
        sitemap_entries.append(
            f"<url><loc>{esc(site_url)}/{slug}/</loc>{lastmod}</url>"
        )

    links = "".join(
        f'<li><a href="/{esc(clean(r["slug"]))}/">{esc(r["title"])}</a></li>'
        for r in rows
    )
    home = f"""<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(args.site_title)}</title>
<meta name="description" content="{html.escape(args.site_description, quote=True)}">
<link rel="canonical" href="{esc(site_url)}/">
</head><body><main><h1>{html.escape(args.site_title)}</h1>
<p>Browse the available reference pages.</p><ul>{links}</ul></main>
<footer>Copyright &copy; {year}. All rights reserved.</footer></body></html>"""
    (output / "index.html").write_text(home, encoding="utf-8")

    sitemap = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f'<url><loc>{esc(site_url)}/</loc></url>'
        + "".join(sitemap_entries) + "</urlset>"
    )
    (output / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    (output / "robots.txt").write_text(
        f"User-agent: *\nAllow: /\nSitemap: {site_url}/sitemap.xml\n",
        encoding="utf-8"
    )

    print("BUILD SUCCESS")
    print("CSV records:", len(rows))
    print("HTML pages:", len(rows) + 1)
    print("Output:", output.resolve())

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("BUILD FAILED:", exc, file=sys.stderr)
        sys.exit(1)
