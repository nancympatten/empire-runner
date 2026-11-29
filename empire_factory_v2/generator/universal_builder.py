import csv, html, re, sys
from pathlib import Path
from datetime import date
from urllib.parse import quote

if len(sys.argv) != 4:
    raise SystemExit("Usage: python universal_builder.py DATA.csv OUTPUT_DIR SITE_URL")

csv_file, output_dir, site_url = sys.argv[1:4]
out = Path(output_dir)
out.mkdir(parents=True, exist_ok=True)
site_url = site_url.rstrip("/")
today = date.today()
today_text = today.strftime("%B %d, %Y")
year = today.year

def esc(value):
    return html.escape(str(value or "").strip())

def slugify(value):
    s = re.sub(r"[^a-z0-9]+", "-", str(value).lower()).strip("-")
    return s or "page"

def first(row, *keys):
    for key in keys:
        value = row.get(key)
        if value and str(value).strip():
            return str(value).strip()
    return ""

def paragraphs(value):
    return "".join(
        f"<p>{esc(part)}</p>"
        for part in re.split(r"\n\s*\n", value.strip())
        if part.strip()
    )

with open(csv_file, newline="", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    if not reader.fieldnames:
        raise SystemExit("ERROR: CSV header missing")
    rows = list(reader)

if not rows:
    raise SystemExit("ERROR: CSV has no data rows")

pages = []
used = set()

for row in rows:
    title = first(row, "title", "keyword", "name", "event_or_calc_name") or "Guide"
    slug = slugify(first(row, "slug", "keyword", "title") or title)

    if slug in used:
        raise SystemExit(f"ERROR: Duplicate slug: {slug}")
    used.add(slug)

    description = first(row, "meta_description", "meta_desc", "description") or title
    heading = first(row, "h1", "heading") or title
    content = first(row, "content", "body", "page_content", "article")
    category = first(row, "category", "niche", "topic")

    sections = []
    if category:
        sections.append(f"<p class='category'>{esc(category)}</p>")
    sections.append(f"<h1>{esc(heading)}</h1>")
    if content:
        sections.append(paragraphs(content))

    # Automatically display useful niche-specific fields.
    excluded = {
        "slug", "title", "keyword", "meta_description", "meta_desc",
        "h1", "heading", "content", "body", "page_content", "article",
        "category", "niche", "topic"
    }

    extra = []
    for key, value in row.items():
        if not value or key.lower() in excluded:
            continue
        if re.fullmatch(r"faq\d+_[qa]", key.lower()):
            continue
        label = re.sub(r"[_-]+", " ", key).strip().title()
        extra.append(f"<tr><th>{esc(label)}</th><td>{esc(value)}</td></tr>")

    if extra:
        sections.append("<h2>Details</h2><table>" + "".join(extra) + "</table>")

    faqs = []
    for i in range(1, 21):
        q = first(row, f"faq{i}_q")
        a = first(row, f"faq{i}_a")
        if q or a:
            faqs.append(f"<section><h3>{esc(q)}</h3><p>{esc(a)}</p></section>")
    if faqs:
        sections.append("<h2>Frequently Asked Questions</h2>" + "".join(faqs))

    source_name = first(row, "source_name")
    source_url = first(row, "source_url")
    if source_name:
        source = esc(source_name)
        if source_url.startswith("https://"):
            source = f'<a href="{esc(source_url)}" rel="nofollow noopener">{source}</a>'
        sections.append(f"<h2>Source</h2><p>{source}</p>")

    sections.append(
        f"<p class='updated'>Updated today · {today_text}</p>"
    )
    sections.append(
        f"<footer>© {year} · All rights reserved.</footer>"
    )

    canonical = f"{site_url}/{quote(slug)}.html"
    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{canonical}">
<style>
body{{font-family:Arial,sans-serif;line-height:1.7;max-width:850px;
margin:35px auto;padding:0 18px;color:#222}}
h1{{line-height:1.25}}table{{border-collapse:collapse;width:100%}}
th,td{{padding:10px;border:1px solid #ddd;text-align:left}}
.updated{{color:#666;font-size:14px;margin-top:35px}}
footer{{border-top:1px solid #ddd;padding-top:15px;color:#666}}
.category{{color:#666}}
</style></head><body><main>
{''.join(sections)}
</main></body></html>"""

    (out / f"{slug}.html").write_text(page, encoding="utf-8")
    pages.append((slug, title))

links = "".join(
    f'<li><a href="{quote(slug)}.html">{esc(title)}</a></li>'
    for slug, title in pages
)

(out / "index.html").write_text(
    f"<!doctype html><html lang='en'><meta charset='utf-8'>"
    f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
    f"<title>Explore</title><h1>Explore</h1><ul>{links}</ul>"
    f"<footer>© {year} · All rights reserved.</footer></html>",
    encoding="utf-8"
)

urls = [f"{site_url}/{quote(slug)}.html" for slug, _ in pages]
urls.append(site_url + "/")
(out / "sitemap.xml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    + "".join(f"<url><loc>{esc(url)}</loc></url>\n" for url in urls)
    + "</urlset>",
    encoding="utf-8"
)

(out / "robots.txt").write_text(
    f"User-agent: *\nAllow: /\nSitemap: {site_url}/sitemap.xml\n",
    encoding="utf-8"
)

print(f"SUCCESS: {len(pages)} landing pages built")
print(f"Updated: {today_text}")
print(f"Copyright: {year}")
print(f"Output: {out.resolve()}")
