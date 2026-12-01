import csv, os, re, io, zipfile, urllib.request
from pathlib import Path
from datetime import date

NICHE = os.environ["EMPIRE_NICHE"]
TARGET = 10000
TODAY = date.today().isoformat()

CONFIG = {
 "postal_codes": ("Global Postal Code Directory","GeoNames Postal Codes","https://download.geonames.org/export/zip/allCountries.zip","postal-codes"),
 "cities": ("Global Cities Directory","GeoNames Cities","https://download.geonames.org/export/dump/cities15000.zip","cities"),
 "admin_divisions": ("Global Administrative Divisions","GeoNames Administrative Divisions","https://download.geonames.org/export/dump/admin2Codes.txt","administrative-divisions"),
 "airports": ("Global Airport Directory","OurAirports","https://davidmegginson.github.io/ourairports-data/airports.csv","airports")
}
title, source, url, filename = CONFIG[NICHE]
def download(url):
    req = urllib.request.Request(url, headers={"User-Agent":"EmpireFactory/2.0"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return r.read()

raw = download(url)
records = []
def add(key, name, country, detail, lat="", lon=""):
    key = str(key).strip()
    name = str(name).strip()
    if not key or not name:
        return
    slug = re.sub(r"[^a-z0-9]+","-",f"{NICHE}-{key}".lower()).strip("-")
    records.append({
      "slug":slug, "keyword":f"{name} {country} {key}",
      "title":f"{name} | {title}"[:70],
      "meta_description":f"Reference information for {name}, {country}. Explore verified source details, identifiers and geographic information.",
      "h1":name, "content":f"{name}\n\nCountry or region: {country}\n\nReference identifier: {key}\n\n{detail}\n\nGeographic coordinates: {lat}, {lon}\n\nThis page presents source-record information for reference and lookup. Consult the original publisher for updates, definitions and data limitations.",
      "category":NICHE, "source_name":source, "source_url":url,
      "verified_date":TODAY, "last_updated":TODAY
    })
    if len(records) >= TARGET:
        raise StopIteration

try:
    if NICHE == "postal_codes":
        z = zipfile.ZipFile(io.BytesIO(raw))
        with z.open(z.namelist()[0]) as f:
            for r in csv.reader(io.TextIOWrapper(f, encoding="utf-8"), delimiter="\t"):
                if len(r) >= 10:
                    add("|".join(r[:3]),r[2],r[0],f"Postal code: {r[1]}; administrative area: {r[3]} {r[4]} {r[5]}",r[9],r[10] if len(r)>10 else "")
    elif NICHE == "cities":
        z = zipfile.ZipFile(io.BytesIO(raw))
        with z.open(z.namelist()[0]) as f:
            for r in csv.reader(io.TextIOWrapper(f, encoding="utf-8"),delimiter="\t"):
                if len(r) >= 19:
                    add(r[0],r[1],r[8],f"Population: {r[14]}; feature class: {r[6]}; feature code: {r[7]}; administrative area: {r[10]}",r[4],r[5])
    elif NICHE == "admin_divisions":
        for line in raw.decode("utf-8").splitlines():
            r=line.split("\t")
            if len(r)>=4:
                add(r[0],r[1],r[0].split(".")[0],f"ASCII name: {r[2]}; GeoNames identifier: {r[3]}")
    elif NICHE == "airports":
        for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
            if r.get("ident") and r.get("name"):
                add(r.get("id") or r["ident"],r["name"],r.get("iso_country",""),f"Airport identifier: {r['ident']}; type: {r.get('type','')}; municipality: {r.get('municipality','')}; elevation: {r.get('elevation_ft','')} ft",r.get("latitude_deg",""),r.get("longitude_deg",""))
except StopIteration:
    pass

unique={}
for r in records:
    unique.setdefault(r["slug"],r)
records=list(unique.values())[:TARGET]
if len(records)<TARGET:
    raise SystemExit(f"STOP: {NICHE} produced only {len(records)} unique records; {TARGET} required. No deployment.")
out=Path("empire_factory_v2/datasets/new_data_empires")/NICHE
out.mkdir(parents=True,exist_ok=True)
with (out/"data.csv").open("w",newline="",encoding="utf-8") as f:
    w=csv.DictWriter(f,fieldnames=records[0].keys())
    w.writeheader()
    w.writerows(records)
print(f"SUCCESS: {NICHE}: {len(records)} real source records")
