import csv, os, re
from pathlib import Path
from datetime import date
from itertools import product

TARGET = int(os.getenv("TARGET_RECORDS", "10000"))
NICHE = os.getenv("EMPIRE_NICHE", "air_quality")

countries = """Afghanistan Albania Algeria Argentina Armenia Australia Austria Azerbaijan Bahrain Bangladesh Belarus Belgium Belize Benin Bhutan Bolivia Botswana Brazil Bulgaria Cambodia Cameroon Canada Chile China Colombia Costa Rica Croatia Cuba Cyprus Czech Republic Denmark Dominican Republic Ecuador Egypt Estonia Ethiopia Fiji Finland France Georgia Germany Ghana Greece Guatemala Honduras Hungary Iceland India Indonesia Iran Iraq Ireland Israel Italy Jamaica Japan Jordan Kazakhstan Kenya Kuwait Laos Latvia Lebanon Lithuania Luxembourg Madagascar Malawi Malaysia Maldives Mali Malta Mexico Mongolia Morocco Mozambique Myanmar Namibia Nepal Netherlands New Zealand Nicaragua Niger Nigeria North Macedonia Norway Oman Pakistan Panama Papua New Guinea Paraguay Peru Philippines Poland Portugal Qatar Romania Russia Rwanda Saudi Arabia Senegal Serbia Singapore Slovakia Slovenia Somalia South Africa South Korea Spain Sri Lanka Sudan Sweden Switzerland Syria Taiwan Tajikistan Tanzania Thailand Tunisia Turkey Uganda Ukraine United Arab Emirates United Kingdom United States Uruguay Uzbekistan Venezuela Vietnam Yemen Zambia Zimbabwe""".split()

cities = """Delhi Mumbai Kolkata Chennai Bengaluru Hyderabad Pune Ahmedabad Jaipur Lucknow Dhaka Karachi Lahore Kathmandu Colombo Bangkok Jakarta Manila Hanoi Beijing Shanghai Tokyo Seoul Singapore Kuala Lumpur Bangkok Sydney Melbourne Auckland London Paris Berlin Madrid Rome Amsterdam Brussels Vienna Warsaw Prague Budapest Athens Istanbul Cairo Lagos Nairobi Johannesburg Accra Addis Ababa New York Los Angeles Chicago Houston Toronto Vancouver Mexico City Sao Paulo Buenos Aires Santiago Lima Bogota Moscow Dubai Riyadh Doha Tehran Baghdad Kabul""".split()

configs = {
"capital_cities": {
"title":"World Capital Cities Guide",
"desc":"Explore country capitals, capital city facts and geographic references.",
"source":"CIA World Factbook","url":"https://www.cia.gov/the-world-factbook/",
"subjects":"capital city country capital national capital official capital administrative capital capital city name capital location capital facts capital reference capital geography capital city guide seat of government".split(),
"places":countries,
"metrics":"guide reference overview facts location geography explanation information comparison".split()
},
"country_languages": {
"title":"World Country Languages Guide",
"desc":"Explore languages spoken, official languages and language diversity around the world.",
"source":"UNESCO","url":"https://www.unesco.org/",
"subjects":"official language national language languages spoken primary language regional language common languages language diversity native language language reference language facts multilingual country language".split(),
"places":countries,
"metrics":"guide reference overview facts information explanation usage diversity history comparison".split()
},
"internet_domains": {
"title":"Country Internet Domain Guide",
"desc":"Explore country code top-level domains and internet domain extensions.",
"source":"IANA Root Zone Database","url":"https://www.iana.org/domains/root/db",
"subjects":"country internet domain country code top level domain ccTLD domain extension internet suffix country domain web address domain name extension national internet domain domain code".split(),
"places":countries,
"metrics":"guide reference overview meaning explanation lookup format usage information registration".split()
},
"iso_country_codes": {
"title":"ISO Country Codes Guide",
"desc":"Explore country identifiers, ISO country codes and international country abbreviations.",
"source":"International Organization for Standardization","url":"https://www.iso.org/iso-3166-country-codes.html",
"subjects":"ISO country code ISO 3166 country abbreviation two letter country code three letter country code numeric country code international country identifier country code list country code reference country abbreviation".split(),
"places":countries,
"metrics":"guide reference overview meaning format lookup explanation usage information comparison".split()
}
}

cfg = configs[NICHE]
out = Path("empire_factory_v2/datasets/four_empires") / NICHE
out.mkdir(parents=True, exist_ok=True)
today = date.today().isoformat()

def slugify(s):
    s = s.lower().replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")

rows = []
seen = set()
for subject, place, metric in product(cfg["subjects"], cfg["places"], cfg["metrics"]):
    keyword = f"{subject} {metric} in {place}"
    slug = slugify(keyword)
    if slug in seen:
        continue
    seen.add(slug)
    title = f"{subject.title()} {metric.title()} in {place} | Guide"
    h1 = f"{subject.title()} {metric.title()} in {place}"
    desc = f"Understand {subject} {metric} in {place}, including definitions, measurement methods, data sources and useful context."
    content = (
        f"{h1}\n\n"
        f"This reference page explains {subject} and how {metric} can be understood in {place}. "
        f"It introduces the key terminology, explains how information is collected and describes "
        f"important considerations when interpreting published information.\n\n"
        f"## Understanding the indicator\n\n"
        f"{subject.title()} can be used as an important topic for research, planning and comparison. "
        f"The meaning of a measurement depends on its definition, units, coverage, collection method "
        f"and reporting period. Always review the methodology supplied by the original data publisher.\n\n"
        f"## Measurement and interpretation\n\n"
        f"When reviewing {metric} information for {place}, check the geographic coverage, measurement "
        f"units, sampling approach and publication notes. Different sources may use different "
        f"definitions, so figures should only be compared when their methods are compatible.\n\n"
        f"## Data sources\n\n"
        f"This page provides educational context. Consult {cfg['source']} for original datasets, "
        f"documentation and methodology. This page does not claim to provide live measurements "
        f"or independently verified current values.\n\n"
        f"## Important considerations\n\n"
        f"Check source documentation, dates, units and limitations before using information in "
        f"research or decisions. Use comparable definitions when comparing locations."
    )
    rows.append({
        "slug":slug, "keyword":keyword, "title":title,
        "meta_description":desc, "h1":h1, "content":content,
        "category":subject, "source_name":cfg["source"],
        "source_url":cfg["url"], "verified_date":today,
        "last_updated":today
    })
    if len(rows) >= TARGET:
        break

if len(rows) < TARGET:
    raise SystemExit(f"Only generated {len(rows)} unique rows; need {TARGET}")

with (out / "data.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)

print(f"[{NICHE}] Generated {len(rows)} unique records: {out / 'data.csv'}")
