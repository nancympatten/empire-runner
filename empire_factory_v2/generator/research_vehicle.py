
import csv, io, re, html, zipfile, urllib.request, datetime, os
from pathlib import Path

URL = "https://www.fueleconomy.gov/feg/epadata/vehicles.csv.zip"
print("Downloading official DOE/EPA vehicle dataset...", flush=True)
raw = urllib.request.urlopen(URL, timeout=180).read()
z = zipfile.ZipFile(io.BytesIO(raw))
name = next(n for n in z.namelist() if n.lower().endswith("vehicles.csv"))
rows = list(csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8-sig")))
print("Source vehicle records:", len(rows), flush=True)

def clean(v):
    return html.escape(str(v or "Not reported").strip())

def slugify(v):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", v.lower())).strip("-")

def number(r, key):
    try:
        x = float(r.get(key, ""))
        return str(int(x)) if x.is_integer() else str(x)
    except:
        return "Not reported"

usable = [r for r in rows if r.get("id") and r.get("make") and r.get("model") and r.get("year")]
usable.sort(key=lambda r: (r.get("make",""), r.get("model",""), r.get("year",""), r.get("id","")))

if len(usable) < 10000:
    raise RuntimeError("Official dataset contains fewer than 10,000 usable records")

out = Path("empire_factory_v2/datasets/vehicle_specs/data.csv")
out.parent.mkdir(parents=True, exist_ok=True)

fields = [
"slug","keyword","title","meta_description","h1","content","category",
"source_name","source_url","verified_date","last_updated",
"faq1_q","faq1_a","faq2_q","faq2_a","faq3_q","faq3_a","related_slugs"
]
today = datetime.date.today().isoformat()
source = "https://www.fueleconomy.gov/feg/epadata/vehicles.csv.zip"
count = 0
seen = set()

with out.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    for r in usable:
        if count >= 10000:
            break
        make, model, year = r["make"].strip(), r["model"].strip(), r["year"].strip()
        vid = r["id"].strip()
        slug = slugify(f"{make}-{model}-vehicle-{vid}")
        if not slug or slug in seen:
            continue
        seen.add(slug)

        fuel = r.get("fuelType1") or r.get("fuelType") or "Not reported"
        combined, city, highway = number(r,"comb08"), number(r,"city08"), number(r,"highway08")
        electric = "electric" in fuel.lower()
        unit = "MPGe" if electric else "MPG"
        engine = number(r,"displ")
        cylinders = number(r,"cylinders")
        transmission = r.get("trany") or "Not reported"
        drive = r.get("drive") or "Not reported"
        vehicle_class = r.get("VClass") or "Vehicle specifications"
        title = f"{year} {make} {model} Fuel Economy and Specifications"
        h1 = f"{year} {make} {model}: Specifications and Fuel Economy"
        keyword = f"{year} {make} {model} specifications"
        description = f"Explore the {year} {make} {model} vehicle specifications, EPA fuel economy, engine, transmission, drivetrain and fuel type."

        content = f"""
<h2>Vehicle overview</h2>
<p>The {clean(year)} {clean(make)} {clean(model)} is listed in the official U.S. Department of Energy and Environmental Protection Agency vehicle dataset. This reference summarizes its reported configuration and fuel economy information.</p>
<h2>EPA fuel economy</h2>
<p>The reported combined rating is <strong>{clean(combined)} {unit}</strong>. The city rating is {clean(city)} {unit}, and the highway rating is {clean(highway)} {unit}. These are official dataset values for this specific vehicle configuration. Ratings can differ between engine, transmission and drivetrain options.</p>
<h2>Engine and drivetrain</h2>
<p>Engine displacement: {clean(engine)} litres. Cylinder count: {clean(cylinders)}. Transmission: {clean(transmission)}. Drivetrain: {clean(drive)}. Fuel type: {clean(fuel)}.</p>
<h2>Vehicle class</h2>
<p>The source classifies this vehicle as {clean(vehicle_class)}. Compare the exact configuration when evaluating vehicles because similarly named models can have different specifications.</p>
<h2>Understanding the figures</h2>
<p>EPA fuel economy ratings are standardized estimates, not a guarantee of real-world consumption. Driving conditions, weather, maintenance, load and driving style can affect actual results. Electric vehicle ratings use MPGe, which is not the same measurement as gasoline MPG.</p>
<h2>Data source and accuracy</h2>
<p>Specifications and efficiency figures on this page are derived from the U.S. DOE and EPA FuelEconomy.gov downloadable vehicle dataset. Consult the official source for revisions, detailed definitions and the latest records.</p>
"""
        w.writerow({
            "slug":slug, "keyword":keyword, "title":title,
            "meta_description":description[:155], "h1":h1,
            "content":content, "category":vehicle_class,
            "source_name":"U.S. Department of Energy and U.S. EPA FuelEconomy.gov",
            "source_url":source, "verified_date":today, "last_updated":today,
            "faq1_q":f"What is the fuel economy of the {year} {make} {model}?",
            "faq1_a":f"The official dataset reports {combined} {unit} combined, {city} {unit} city and {highway} {unit} highway for this configuration.",
            "faq2_q":f"What engine and drivetrain does this {make} {model} have?",
            "faq2_a":f"The dataset lists {engine} litre displacement, {cylinders} cylinders, {transmission} transmission and {drive} drivetrain.",
            "faq3_q":"Where do these vehicle specifications come from?",
            "faq3_a":"They are sourced from the U.S. DOE and EPA FuelEconomy.gov vehicle dataset. Ratings are estimates and may differ from real-world results.",
            "related_slugs":""
        })
        count += 1
        if count % 1000 == 0:
            print(f"CSV progress: {count}/10000", flush=True)

print(f"CSV COMPLETE: {count} records at {out}", flush=True)
