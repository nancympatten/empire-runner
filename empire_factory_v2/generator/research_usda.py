import csv, io, os, re, sys, json, zipfile, urllib.request
from pathlib import Path
from datetime import date
from collections import defaultdict

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "datasets" / "food" / "data.csv"
CACHE = Path("/tmp/usda-food-data")
TARGET = int(os.getenv("TARGET_RECORDS", "10000"))
TODAY = date.today().isoformat()

DATASETS = [
    ("Foundation Foods", "2026-10-29",
     "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_foundation_food_csv_2026-10-29.zip"),
    ("FNDDS 2021-2023", "2024-10-31",
     "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_survey_food_csv_2024-10-31.zip"),
    ("SR Legacy", "2018-04-01",
     "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip"),
    ("Branded Foods", "2026-10-29",
     "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_branded_food_csv_2026-10-29.zip"),
]

NUTRIENT_IDS = {
    "energy": {1008, 2047, 2048},
    "protein": {1003},
    "fat": {1004},
    "carbs": {1005},
}

def download(url, path):
    if path.exists() and path.stat().st_size > 1000:
        return
    print("Downloading:", url, flush=True)
    req = urllib.request.Request(url, headers={"User-Agent": "EmpireFoodResearch/1.0"})
    with urllib.request.urlopen(req, timeout=180) as response, path.open("wb") as f:
        while True:
            block = response.read(1024 * 1024)
            if not block:
                break
            f.write(block)
    print("Downloaded MB:", round(path.stat().st_size / 1048576, 1), flush=True)

def member(z, name):
    for n in z.namelist():
        if n.rsplit("/", 1)[-1].lower() == name.lower():
            return n
    return None

def read_csv_member(z, name):
    found = member(z, name)
    if not found:
        return []
    with z.open(found) as raw:
        text = io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline="")
        return list(csv.DictReader(text))

def slugify(text, fdc_id):
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (slug[:75].rstrip("-") or "food") + "-" + str(fdc_id)

def extract_dataset(label, release, url, records):
    archive = CACHE / (label.lower().replace(" ", "_") + ".zip")
    download(url, archive)
    print("Processing:", label, flush=True)

    with zipfile.ZipFile(archive) as z:
        foods = read_csv_member(z, "food.csv")
        if not foods:
            print("No food.csv found in", label)
            return

        food_map = {}
        for f in foods:
            fid = f.get("fdc_id", "")
            name = (f.get("description") or "").strip()
            if fid and name:
                food_map[fid] = {
                    "name": name,
                    "category": f.get("food_category_id", "") or label
                }

        nutrient_file = member(z, "food_nutrient.csv")
        if not nutrient_file:
            print("No food_nutrient.csv found in", label)
            return

        values = defaultdict(dict)
        with z.open(nutrient_file) as raw:
            text = io.TextIOWrapper(raw, encoding="utf-8-sig", errors="replace", newline="")
            for row in csv.DictReader(text):
                fid = row.get("fdc_id", "")
                try:
                    nid = int(float(row.get("nutrient_id", "")))
                    amount = float(row.get("amount", ""))
                except (ValueError, TypeError):
                    continue
                if fid in food_map:
                    for key, ids in NUTRIENT_IDS.items():
                        if nid in ids and key not in values[fid]:
                            values[fid][key] = amount

        for fid, item in food_map.items():
            v = values.get(fid, {})
            if "energy" not in v:
                continue
            name = item["name"]
            normalized = re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()
            if len(normalized) < 2:
                continue
            if normalized in records:
                continue

            energy = v["energy"]
            if energy < 0 or energy > 1000:
                continue

            def nutrient_text(key):
                return f"{v[key]:g} grams" if key in v else "not reported in this record"

            records[normalized] = {
                "slug": slugify(name, fid),
                "keyword": "calories in " + name,
                "title": name + " Nutrition Facts and Calories",
                "meta_description": (
                    "Explore USDA food composition data for " + name +
                    ", including reported calories and available macronutrients."
                ),
                "h1": name + " Nutrition Facts",
                "content": (
                    "USDA FoodData Central lists " + name +
                    " with approximately " + f"{energy:g}" +
                    " kilocalories per 100 grams. " +
                    "Protein: " + nutrient_text("protein") +
                    "; total fat: " + nutrient_text("fat") +
                    "; carbohydrates: " + nutrient_text("carbs") +
                    ". Values depend on the specific food record and preparation. "
                    "This page reports the source record and is not individualized dietary advice."
                ),
                "category": item["category"],
                "source_name": "USDA FoodData Central - " + label,
                "source_url": url,
                "verified_date": TODAY,
                "last_updated": release,
                "faq1_q": "How many calories are reported?",
                "faq1_a": f"The USDA record reports {energy:g} kcal per 100 grams.",
                "faq2_q": "Are these values for every variety?",
                "faq2_a": "No. Values apply to the specific USDA food record shown.",
                "faq3_q": "Where does this information come from?",
                "faq3_a": "The source is the USDA FoodData Central dataset.",
                "related_slugs": ""
            }

        print(label, "unique records collected:", len(records), flush=True)

def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    records = {}

    for label, release, url in DATASETS[:3]:
        extract_dataset(label, release, url, records)
        if len(records) >= TARGET:
            break

    if len(records) < TARGET:
        print("Fallback: adding Branded Foods dataset.", flush=True)
        label, release, url = DATASETS[3]
        extract_dataset(label, release, url, records)

    if len(records) < TARGET:
        raise SystemExit(
            f"Only {len(records)} unique food records found; target is {TARGET}. "
            "No incomplete 10,000-row file will be reported as complete."
        )

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "slug","keyword","title","meta_description","h1","content",
        "category","source_name","source_url","verified_date",
        "last_updated","faq1_q","faq1_a","faq2_q","faq2_a",
        "faq3_q","faq3_a","related_slugs"
    ]
    selected = list(records.values())[:TARGET]
    with OUT.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(selected)

    print("RESEARCH COMPLETE")
    print("Unique records:", len(selected))
    print("CSV:", OUT)
    print("Source: USDA FoodData Central")

if __name__ == "__main__":
    main()
