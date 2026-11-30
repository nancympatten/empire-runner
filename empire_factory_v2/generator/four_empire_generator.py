import csv, os, re
from pathlib import Path
from datetime import date
from itertools import product

TARGET = int(os.getenv("TARGET_RECORDS", "10000"))
NICHE = os.getenv("EMPIRE_NICHE", "air_quality")

countries = """Afghanistan Albania Algeria Argentina Armenia Australia Austria Azerbaijan Bahrain Bangladesh Belarus Belgium Belize Benin Bhutan Bolivia Botswana Brazil Bulgaria Cambodia Cameroon Canada Chile China Colombia Costa Rica Croatia Cuba Cyprus Czech Republic Denmark Dominican Republic Ecuador Egypt Estonia Ethiopia Fiji Finland France Georgia Germany Ghana Greece Guatemala Honduras Hungary Iceland India Indonesia Iran Iraq Ireland Israel Italy Jamaica Japan Jordan Kazakhstan Kenya Kuwait Laos Latvia Lebanon Lithuania Luxembourg Madagascar Malawi Malaysia Maldives Mali Malta Mexico Mongolia Morocco Mozambique Myanmar Namibia Nepal Netherlands New Zealand Nicaragua Niger Nigeria North Macedonia Norway Oman Pakistan Panama Papua New Guinea Paraguay Peru Philippines Poland Portugal Qatar Romania Russia Rwanda Saudi Arabia Senegal Serbia Singapore Slovakia Slovenia Somalia South Africa South Korea Spain Sri Lanka Sudan Sweden Switzerland Syria Taiwan Tajikistan Tanzania Thailand Tunisia Turkey Uganda Ukraine United Arab Emirates United Kingdom United States Uruguay Uzbekistan Venezuela Vietnam Yemen Zambia Zimbabwe""".split()

cities = """Delhi Mumbai Kolkata Chennai Bengaluru Hyderabad Pune Ahmedabad Jaipur Lucknow Dhaka Karachi Lahore Kathmandu Colombo Bangkok Jakarta Manila Hanoi Beijing Shanghai Tokyo Seoul Singapore Kuala Lumpur Bangkok Sydney Melbourne Auckland London Paris Berlin Madrid Rome Amsterdam Brussels Vienna Warsaw Prague Budapest Athens Istanbul Cairo Lagos Nairobi Johannesburg Accra Addis Ababa New York Los Angeles Chicago Houston Toronto Vancouver Mexico City Sao Paulo Buenos Aires Santiago Lima Bogota Moscow Dubai Riyadh Doha Tehran Baghdad Kabul""".split()

configs = {
"time_zones": {
"title":"Global Time Zone Guide",
"desc":"Explore world time zones, UTC offsets and time differences.",
"source":"IANA Time Zone Database","url":"https://www.iana.org/time-zones",
"subjects":"time zone UTC offset GMT offset daylight saving time standard time summer time winter time international date line time difference time conversion local time world clock time zone abbreviation UTC plus UTC minus time zone rules time zone database".split(),
"places":cities+countries,
"metrics":"guide explanation overview meaning conversion comparison reference rules history usage".split()
},
"calling_codes": {
"title":"Country Calling Code Hub",
"desc":"Explore international telephone calling codes and dialing prefixes.",
"source":"International Telecommunication Union","url":"https://www.itu.int/",
"subjects":"international calling code country phone code telephone dialing code international dialing prefix country calling prefix phone number format E164 dialing from abroad international telephone number mobile dialing landline dialing country code lookup".split(),
"places":countries,
"metrics":"guide explanation format dialing instructions reference lookup overview international calls phone number structure".split()
},
"currency_codes": {
"title":"World Currency Codes",
"desc":"Explore world currencies, currency names, symbols and ISO codes.",
"source":"Unicode CLDR Currency Data","url":"https://cldr.unicode.org/",
"subjects":"currency code currency symbol currency name ISO 4217 currency minor unit currency decimal digits currency abbreviation monetary unit national currency banknote coin currency formatting currency display currency fraction digits".split(),
"places":countries,
"metrics":"guide reference meaning format overview usage explanation international comparison currency data".split()
},
"public_holidays": {
"title":"Global Public Holidays Guide",
"desc":"Explore public holidays, national observances and holiday calendars around the world.",
"source":"Nager.Date Public Holidays","url":"https://date.nager.at/",
"subjects":"public holidays national holidays bank holidays government holidays federal holidays regional holidays national observances religious holidays cultural festivals independence day national day remembrance day school holidays holiday calendar".split(),
"places":countries,
"metrics":"calendar guide overview planning reference observance types date rules holiday information regional differences".split()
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
