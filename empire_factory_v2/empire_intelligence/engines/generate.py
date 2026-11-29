#!/usr/bin/env python3
import csv, json, os, re, sys, time, urllib.request, urllib.error
from pathlib import Path
from datetime import date
from decimal import Decimal, InvalidOperation
from unit_rules import conversion_factor

ROOT = Path(__file__).resolve().parents[2]
PROMPTS = ROOT / "empire_intelligence/prompts"
OUT = ROOT / "datasets/unit_converter/data.csv"
LOG = ROOT / "empire_intelligence/logs/generator.log"
MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
TARGET = int(os.getenv("TARGET_RECORDS", "10000"))
BATCH = int(os.getenv("BATCH_SIZE", "10"))

FIELDS = [
    "slug", "keyword", "title", "meta_description", "h1",
    "content", "category", "source_name", "source_url",
    "verified_date", "last_updated",
    "faq1_q", "faq1_a", "faq2_q", "faq2_a",
    "faq3_q", "faq3_a", "related_slugs",
    "conversion_dimension", "from_unit", "to_unit", "conversion_factor"
]

def log(message):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    line = f"{date.today().isoformat()} {message}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")

def get_keys():
    raw = os.getenv("GEMINI_KEYS_8", "") or os.getenv("GEMINI_API_KEY", "")
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            values = parsed
        elif isinstance(parsed, dict):
            values = list(parsed.values())
        else:
            values = re.split(r"[,;\n]+", raw)
    except json.JSONDecodeError:
        values = re.split(r"[,;\n]+", raw)
    keys = list(dict.fromkeys(x.strip() for x in values if x.strip()))
    if not keys:
        raise RuntimeError("No Gemini API keys found in GitHub Secrets.")
    return keys

def read_existing():
    rows, slugs, keywords = [], set(), set()
    if OUT.exists():
        with OUT.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            missing = [x for x in FIELDS[:11] if x not in (reader.fieldnames or [])]
            if missing:
                raise RuntimeError("Existing CSV has missing columns: " + ",".join(missing))
            for row in reader:
                rows.append({k: row.get(k, "") or "" for k in FIELDS})
                slugs.add(row["slug"].strip())
                keywords.add(row["keyword"].strip().casefold())
    return rows, slugs, keywords

def save(rows):
    OUT.parent.mkdir(parents=True, exist_ok=True)
    temp = OUT.with_suffix(".csv.tmp")
    with temp.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(OUT)

def parse_response(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    data = json.loads(text)
    if isinstance(data, dict):
        data = data.get("records", data.get("pages", []))
    if not isinstance(data, list):
        raise ValueError("Gemini response is not a JSON array.")
    return data

def request_batch(keys, key_index, prompt, existing_slugs, existing_keywords):
    errors = []
    for attempt in range(8):
        key = keys[(key_index + attempt) % len(keys)]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.3
            }
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
            method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as response:
                result = json.loads(response.read().decode())
            text = result["candidates"][0]["content"]["parts"][0]["text"]
            records = parse_response(text)
            accepted = []
            for r in records:
                if not isinstance(r, dict):
                    continue
                row = {field: str(r.get(field, "") or "").strip() for field in FIELDS}
                slug = row["slug"]
                keyword = row["keyword"].casefold()
                if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
                    continue
                if not keyword or slug in existing_slugs or keyword in existing_keywords:
                    continue
                if any(not row[x] for x in FIELDS[:7]):
                    continue

                try:
                    expected = conversion_factor(
                        row["conversion_dimension"],
                        row["from_unit"],
                        row["to_unit"]
                    )
                    claimed = Decimal(row["conversion_factor"])
                    tolerance = max(abs(expected), Decimal("1")) * Decimal("1e-12")
                    if not claimed.is_finite() or abs(claimed - expected) > tolerance:
                        continue
                    row["conversion_factor"] = str(expected)
                except (ValueError, InvalidOperation, KeyError):
                    continue
                if row["source_url"] and not row["source_url"].startswith("https://"):
                    continue
                for field in ("verified_date", "last_updated"):
                    if row[field]:
                        date.fromisoformat(row[field])
                accepted.append(row)
                existing_slugs.add(slug)
                existing_keywords.add(keyword)
            if not accepted:
                raise ValueError("Batch contained no valid unique records.")
            return accepted, (key_index + 1) % len(keys)
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:500]
            errors.append(f"HTTP {e.code}: {detail}")
            if e.code not in (429, 500, 502, 503, 504):
                break
            time.sleep(min(60, 2 ** min(attempt, 6)))
        except Exception as e:
            errors.append(str(e)[:500])
            time.sleep(min(30, 2 ** min(attempt, 5)))
    raise RuntimeError("Batch failed after retries: " + " | ".join(errors[-3:]))

def main():
    keys = get_keys()
    master = (PROMPTS / "MASTER_PROMPT.txt").read_text(encoding="utf-8")
    niche = (PROMPTS / "unit_converter.txt").read_text(encoding="utf-8")
    rows, slugs, keywords = read_existing()
    key_index = 0
    log(f"START model={MODEL} existing={len(rows)} target={TARGET} keys={len(keys)}")
    while len(rows) < TARGET:
        count = min(BATCH, TARGET - len(rows))
        prompt = f"""{master}

NICHE INSTRUCTIONS:
{niche}

TASK:
Create exactly {count} new records for unit conversion pages.
Return ONLY a JSON array. Each object must contain these CSV fields:
{json.dumps(FIELDS)}

Create distinct, useful conversion intents. Use established conversion facts only.
Do not invent sources, source URLs, statistics, or verification dates.
If a source cannot be confidently identified, leave source fields and verified_date blank.
Use today's date for last_updated: {date.today().isoformat()}.
Do not repeat these existing slugs: {json.dumps(sorted(slugs)[-300:])}
Do not repeat these existing keywords: {json.dumps(sorted(keywords)[-300:])}
Each content field must explain the conversion clearly and accurately.
"""
        accepted, key_index = request_batch(keys, key_index, prompt, slugs, keywords)
        rows.extend(accepted)
        save(rows)
        log(f"CHECKPOINT records={len(rows)}/{TARGET} accepted={len(accepted)}")
    log(f"COMPLETE records={len(rows)} file={OUT}")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log(f"FATAL {type(exc).__name__}: {exc}")
        raise
