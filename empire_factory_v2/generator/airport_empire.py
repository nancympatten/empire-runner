import csv, io, os, re, html, datetime, urllib.request
from pathlib import Path
from collections import defaultdict

BASE = "https://davidmegginson.github.io/ourairports-data/"
SITE = "https://global-airport-codes.pages.dev"
TODAY = datetime.date.today().isoformat()
GSC = os.getenv("GSC_VERIFICATION_CODE", "").strip()
OUT = Path("empire_factory_v2/datasets/airport_codes/data.csv")
DIST = Path("dist")

def fetch(name):
    print("Downloading " + name, flush=True)
    req = urllib.request.Request(BASE + name, headers={"User-Agent":"EmpireFactory/1.0"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return list(csv.DictReader(io.TextIOWrapper(r, encoding="utf-8-sig")))

def esc(v):
    return html.escape(str(v or "Not listed"), quote=True)

def slug(v):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", v.lower())).strip("-")

def document(title, description, canonical, body):
    verify = ('<meta name="google-site-verification" content="' + esc(GSC) + '">') if GSC else ""
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>' + esc(title) + '</title>'
        '<meta name="description" content="' + esc(description) + '">'
        '<link rel="canonical" href="' + esc(canonical) + '">'
        '<meta name="robots" content="index,follow">' + verify +
        '<style>body{margin:0;background:#f5f8fc;color:#263445;font:17px/1.7 system-ui,sans-serif}'
        'header{background:#102b46;color:white;padding:22px}header a{color:white}'
        'main{max-width:950px;margin:25px auto;background:white;padding:30px;border-radius:14px}'
        'h1{font-size:36px;color:#123b60;line-height:1.2}'
        'h2{font-size:25px;color:#174e70;border-bottom:1px solid #ddd;padding-bottom:7px;margin-top:30px}'
        '.panel{background:#eef4fa;padding:17px;border-radius:10px}a{color:#075da8}'
        '</style></head><body><header><a href="/"><strong>Global Airport Codes</strong></a></header>'
        '<main>' + body + '</main></body></html>'
    )

print("===== AIRPORT DATA DOWNLOAD =====", flush=True)
airports = fetch("airports.csv")
runways = fetch("runways.csv")
frequencies = fetch("airport-frequencies.csv")

rw = defaultdict(list)
fq = defaultdict(list)
for r in runways:
    rw[r.get("airport_ident","")].append(r)
for r in frequencies:
    fq[r.get("airport_ident","")].append(r)

eligible = [
    a for a in airports
    if a.get("type") in ("large_airport","medium_airport","small_airport")
    and a.get("name") and a.get("iso_country") and a.get("id")
]

def score(a):
    return (
        (100 if a.get("scheduled_service") == "yes" else 0)
        + {"large_airport":40,"medium_airport":30,"small_airport":10}.get(a.get("type"),0)
        + (20 if a.get("iata_code") else 0)
        + (12 if a.get("icao_code") else 0)
        + min(len(rw[a.get("ident","")]),5)*3
    )

eligible.sort(key=lambda a: (-score(a), a.get("name","").lower(), a.get("id","")))
if len(eligible) < 10000:
    raise RuntimeError("Fewer than 10,000 eligible real airport records; refusing to fabricate data")

selected = eligible[:10000]
OUT.parent.mkdir(parents=True, exist_ok=True)
DIST.mkdir(parents=True, exist_ok=True)

fields = [
    "slug","keyword","title","meta_description","h1","content","category",
    "source_name","source_url","verified_date","last_updated",
    "faq1_q","faq1_a","faq2_q","faq2_a","faq3_q","faq3_a","related_slugs"
]
sitemap = []
home = []

with OUT.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()

    for i, a in enumerate(selected, 1):
        ident = a.get("ident","")
        name = a.get("name","Airport")
        city = a.get("municipality") or "Not listed"
        country = a.get("iso_country","")
        iata = a.get("iata_code") or "Not listed"
        icao = a.get("icao_code") or "Not listed"
        airport_rw = rw[ident]
        open_rw = [r for r in airport_rw if str(r.get("closed","")).lower() not in ("1","yes","true")]
        lengths = []
        for r in open_rw:
            try:
                n = float(r.get("length_ft") or 0)
                if n > 0:
                    lengths.append(n)
            except ValueError:
                pass
        longest = f"{int(max(lengths)):,} feet" if lengths else "Not reported"
        radio = fq[ident]
        radio_types = sorted(set(r.get("type","") for r in radio if r.get("type")))
        surfaces = sorted(set(r.get("surface","") for r in open_rw if r.get("surface")))
        page_slug = slug(name + "-" + ident + "-" + str(a["id"]))
        title = name + " Airport Codes, Location and Runways"
        description = "Airport codes, location, elevation, runway records and radio directory information for " + name + "."

        content = (
            "<h2>Airport overview</h2><p>" + esc(name) + " is listed as a " +
            esc(a.get("type","").replace("_"," ")) + " in the OurAirports directory. "
            "Its listed municipality is " + esc(city) + " in country code " + esc(country) + ".</p>"
            "<h2>Airport codes and identification</h2><p>OurAirports identifier: " +
            esc(ident) + ". IATA code: " + esc(iata) + ". ICAO code: " + esc(icao) +
            ". A code marked Not listed was not supplied in the source record.</p>"
            "<h2>Location and elevation</h2><p>Latitude: " + esc(a.get("latitude_deg")) +
            ". Longitude: " + esc(a.get("longitude_deg")) + ". Elevation: " +
            esc(a.get("elevation_ft")) + " feet, if supplied.</p>"
            "<h2>Runway information</h2><p>The directory contains " +
            str(len(airport_rw)) + " runway records, of which " + str(len(open_rw)) +
            " are not marked closed. Longest reported open runway: " + longest +
            ". Recorded surface types: " + esc(", ".join(surfaces) or "Not reported") + ".</p>"
            "<h2>Radio frequency directory</h2><p>The source lists " + str(len(radio)) +
            " radio frequency records. Recorded service types: " +
            esc(", ".join(radio_types) or "Not reported") +
            ". Always verify operational frequencies with current official aviation publications.</p>"
            "<h2>Scheduled service and facility type</h2><p>Scheduled service flag: " +
            esc(a.get("scheduled_service")) + ". Facility type: " +
            esc(a.get("type","").replace("_"," ")) + ". This is directory information, not live flight status.</p>"
            "<h2>Data source and limitations</h2><p>Source: OurAirports public data, retrieved " +
            TODAY + ". Community-maintained information may be incomplete or outdated. "
            "Use official aviation authorities for operational and safety decisions.</p>"
        )

        writer.writerow({
            "slug":page_slug,
            "keyword":name + " airport code and runway information",
            "title":title,
            "meta_description":description[:155],
            "h1":name + ": Airport Information and Codes",
            "content":content,
            "category":a.get("type","airport"),
            "source_name":"OurAirports Open Data",
            "source_url":"https://ourairports.com/data/",
            "verified_date":TODAY,
            "last_updated":TODAY,
            "faq1_q":"What are the airport codes for " + name + "?",
            "faq1_a":"The source lists IATA " + iata + " and ICAO " + icao + ".",
            "faq2_q":"Does " + name + " have runway information?",
            "faq2_a":"The source lists " + str(len(airport_rw)) + " runway records. Longest reported open runway: " + longest + ".",
            "faq3_q":"Where can I verify information about " + name + "?",
            "faq3_a":"Use OurAirports for directory data and official aviation authorities for operational information.",
            "related_slugs":""
        })

        body = (
            "<h1>" + esc(name) + ": Airport Information and Codes</h1>"
            "<p>Airport directory profile · Updated " + TODAY + "</p>"
            '<div class="panel"><strong>Airport identifier:</strong> ' + esc(ident) +
            "<br><strong>IATA:</strong> " + esc(iata) +
            "<br><strong>ICAO:</strong> " + esc(icao) +
            "<br><strong>Location:</strong> " + esc(city) + ", " + esc(country) + "</div>"
            "<h2>Airport location</h2><p>Region: " + esc(a.get("iso_region")) +
            ". Coordinates: " + esc(a.get("latitude_deg")) + ", " +
            esc(a.get("longitude_deg")) + ". Elevation: " + esc(a.get("elevation_ft")) + " feet.</p>"
            "<h2>Airport codes</h2><p>IATA: " + esc(iata) + ". ICAO: " + esc(icao) +
            ". Local code: " + esc(a.get("local_code")) + ".</p>"
            "<h2>Runway records</h2><p>Total: " + str(len(airport_rw)) +
            ". Not marked closed: " + str(len(open_rw)) + ". Longest reported open runway: " + longest + ".</p>"
            "<h2>Radio frequencies</h2><p>Directory records: " + str(len(radio)) +
            ". Service types: " + esc(", ".join(radio_types) or "Not reported") + ".</p>"
            "<h2>Data source and limitations</h2><p>OurAirports public data retrieved " +
            TODAY + ". This directory is not an operational flight-planning reference. "
            "Verify safety-critical information with official authorities.</p>"
        )

        folder = DIST / page_slug
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(
            document(title, description, SITE + "/" + page_slug + "/", body),
            encoding="utf-8"
        )
        sitemap.append(SITE + "/" + page_slug + "/")
        if i <= 150:
            home.append('<li><a href="/' + esc(page_slug) + '/">' +
                        esc(name) + '</a> — ' + esc(city) + ', ' + esc(country) + '</li>')
        if i % 500 == 0:
            print(f"Generation progress: {i}/10000", flush=True)

home_body = (
    "<h1>Global Airport Codes and Runway Directory</h1>"
    "<p>Explore airport identifiers, locations, runway directory records and radio information.</p>"
    "<h2>Airport directory</h2><ul>" + "".join(home) + "</ul>"
    "<p>Individual profiles provide source-reported details. This directory is not an operational flight-planning resource.</p>"
)
(DIST / "index.html").write_text(
    document("Global Airport Codes and Runway Directory",
             "Worldwide airport codes, locations and runway directory.",
             SITE + "/", home_body),
    encoding="utf-8"
)
(DIST / "robots.txt").write_text(
    "User-agent: *\nAllow: /\nSitemap: " + SITE + "/sitemap.xml\n",
    encoding="utf-8"
)
with (DIST / "sitemap.xml").open("w", encoding="utf-8") as f:
    f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
    f.write('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
    for url in [SITE + "/"] + sitemap:
        f.write("<url><loc>" + html.escape(url) +
                "</loc><lastmod>" + TODAY + "</lastmod></url>\n")
    f.write("</urlset>\n")

print("BUILD COMPLETE: 10,000 pages", flush=True)
print("Real HTML H1/H2 headings: enabled", flush=True)
print("Google verification meta tag: " + ("enabled" if GSC else "Secret unavailable"), flush=True)
print("CSV:", OUT, flush=True)
