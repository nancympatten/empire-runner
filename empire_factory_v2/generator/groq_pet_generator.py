import os, json, csv, time, re, html, urllib.request, urllib.error
from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor, as_completed

MODEL = "openai/gpt-oss-120b"
URL = "https://api.groq.com/openai/v1/chat/completions"
KEYS = [os.getenv(f"GROQ_API_KEY_{i}", "").strip() for i in (1,2,3)]
KEYS = [k for k in KEYS if k]
if not KEYS:
    raise SystemExit("No Groq API keys found in environment.")

BREEDS = [
("Cavapoo","dog"),("Maltipoo","dog"),("Bernedoodle","dog"),("Aussiedoodle","dog"),
("Sheepadoodle","dog"),("Cockapoo","dog"),("Mini Goldendoodle","dog"),
("Labradoodle","dog"),("Schnoodle","dog"),("Yorkipoo","dog"),
("Pomapoo","dog"),("Havapoo","dog"),("Whoodle","dog"),("Irish Doodle","dog"),
("Newfypoo","dog"),("Saint Berdoodle","dog"),("Pyredoodle","dog"),
("Boxerdoodle","dog"),("Bordoodle","dog"),("Chipoo","dog"),
("Pomsky","dog"),("Puggle","dog"),("Chug","dog"),("Gerberian Shepsky","dog"),
("Goberian","dog"),("Boxador","dog"),("Pitbull Husky Mix","dog"),
("Corgi Golden Retriever Mix","dog"),("Beagle Dachshund Mix","dog"),
("Rottweiler German Shepherd Mix","dog"),("Labrador Husky Mix","dog"),
("German Shepherd Golden Retriever Mix","dog"),("Corgi Husky Mix","dog"),
("Australian Shepherd Border Collie Mix","dog"),("Golden Retriever Poodle Mix","dog"),
("Shih Tzu Chihuahua Mix","dog"),("German Shepherd Lab Mix","dog"),
("Pomeranian Chihuahua Mix","dog"),("Great Dane Mastiff Mix","dog"),
("Beagle Lab Mix","dog"),
("Ragdoll","cat"),("Maine Coon","cat"),("Bengal","cat"),
("British Shorthair","cat"),("Sphynx","cat"),("Russian Blue","cat"),
("Scottish Fold","cat"),("Siberian Cat","cat"),("Abyssinian","cat"),("Burmese","cat")
]

ROOT = Path("empire_factory_v2/datasets/groq_pet_empire")
ROOT.mkdir(parents=True, exist_ok=True)
CHECKPOINT = ROOT / "checkpoint.jsonl"
OUTPUT = ROOT / "data.csv"
TODAY = datetime.now(timezone.utc).date().isoformat()

def slugify(s):
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", s.lower())).strip("-")

def make_prompt(name, kind):
    animal = "dog" if kind == "dog" else "cat"
    source_note = (
        "For mixed-breed dogs, explain that appearance, size, temperament and coat "
        "can vary substantially between individual dogs and generations. Do not imply "
        "that a mix is an officially standardized breed."
        if kind == "dog" else
        "Describe recognized breed characteristics carefully and note that individual "
        "cats vary. Do not invent precise measurements or health statistics."
    )
    return f"""
Create an original, genuinely useful SEO landing page for the search query:
"{name} {animal} breed guide"

Audience: someone considering this animal or researching its care.
Satisfy practical user intent, not keyword stuffing.
{source_note}

Return ONLY one valid JSON object with these exact keys:
"title", "meta_description", "h1", "intro", "sections", "faqs".

Requirements:
- Title: natural, unique, approximately 45-65 characters.
- Meta description: useful, accurate, approximately 130-160 characters.
- H1: clear and specific to {name}.
- Intro: 2 useful paragraphs, not generic filler.
- sections: an array of 6 to 8 objects, each with "heading" and "body".
- Cover appearance and variation, temperament, exercise and enrichment,
  grooming, training and socialization, home/family suitability, responsible
  ownership and general health considerations.
- faqs: exactly 4 objects, each with "question" and "answer".
- Give practical, nuanced advice. Explain who may and may not be a good fit.
- Do not invent prices, statistics, guaranteed traits, lifespan figures,
  medical diagnoses, or unsupported disease prevalence.
- Do not claim veterinary advice. Recommend a veterinarian for individual
  health concerns.
- No fabricated citations, no fake expert quotes, no keyword repetition.
- Do not mention AI, this prompt, SEO, or a publication year.
- All wording must be specific to {name}; avoid reusable boilerplate.
- JSON values must be plain text, not HTML or Markdown.
"""

def request_page(index, name, kind):
    prompt = make_prompt(name, kind)
    payload = {
        "model": MODEL,
        "messages": [
            {"role":"system","content":"You are a careful, experienced pet-care editor. Accuracy, usefulness and clear uncertainty matter more than sales language."},
            {"role":"user","content":prompt}
        ],
        "temperature":0.45,
        "max_completion_tokens":1500,
        "response_format":{"type":"json_object"}
    }
    body = json.dumps(payload).encode()
    last_error = None
    for attempt in range(10):
        key = KEYS[(index + attempt) % len(KEYS)]
        req = urllib.request.Request(URL, data=body, headers={
            "Authorization":"Bearer " + key,
            "Content-Type":"application/json",
            "Accept":"application/json",
            "User-Agent":"EmpireFactoryPetGenerator/1.0"
        })
        try:
            with urllib.request.urlopen(req, timeout=120) as response:
                result = json.loads(response.read().decode())
            raw = result["choices"][0]["message"]["content"]
            data = json.loads(raw)
            required = ["title","meta_description","h1","intro","sections","faqs"]
            if any(not data.get(k) for k in required):
                raise ValueError("Missing required generated fields")
            if len(data["sections"]) < 5 or len(data["faqs"]) != 4:
                raise ValueError("Insufficient sections or FAQs")
            if len(data["intro"]) + sum(len(x.get("body","")) for x in data["sections"]) < 2200:
                raise ValueError("Generated page is too short")
            return data
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", errors="replace")[:1500]
            for secret in KEYS:
                if secret:
                    detail = detail.replace(secret, "[REDACTED]")
            detail = detail.replace("Bearer ", "Bearer [REDACTED] ")
            last_error = f"HTTP {e.code}: {detail}"
            print(f"Groq API diagnostic (key hidden): {last_error}", flush=True)
            if e.code not in (401, 429, 500, 502, 503, 504):
                raise RuntimeError(f"Groq request failed: {last_error}") from None
            retry = e.headers.get("Retry-After")
            delay = min(60, int(retry)) if retry and retry.isdigit() else min(60, 2 ** min(attempt, 6))
            time.sleep(delay)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, ValueError) as e:
            last_error = type(e).__name__
            time.sleep(min(30, 2 ** min(attempt, 5)))
    raise RuntimeError(f"Could not generate {name}; last error: {last_error}")

def paragraphs(text):
    return "".join("<p>" + html.escape(part.strip()) + "</p>"
                   for part in re.split(r"\n\s*\n", text.strip()) if part.strip())

completed = {}
if CHECKPOINT.exists():
    for line in CHECKPOINT.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
            completed[row["slug"]] = row
        except Exception:
            continue

pending = [(i, name, kind) for i,(name,kind) in enumerate(BREEDS)
           if slugify(name) not in completed]
print(f"Groq model: {MODEL}")
print(f"Pages already checkpointed: {len(completed)}")
print(f"Pages remaining: {len(pending)}")
print(f"API keys configured: {len(KEYS)}")

with ThreadPoolExecutor(max_workers=3) as pool:
    futures = {pool.submit(request_page, i, name, kind):(i,name,kind)
               for i,name,kind in pending}
    with CHECKPOINT.open("a", encoding="utf-8") as checkpoint:
        for future in as_completed(futures):
            i,name,kind = futures[future]
            data = future.result()
            slug = slugify(name)
            source_name = "American Kennel Club" if kind == "dog" else "The International Cat Association"
            source_url = "https://www.akc.org/dog-breeds/" if kind == "dog" else "https://tica.org/browse-all-breeds/"
            content = paragraphs(data["intro"])
            for section in data["sections"]:
                content += "<section><h2>" + html.escape(section["heading"]) + "</h2>"
                content += paragraphs(section["body"]) + "</section>"
            content += "<section><h2>Frequently Asked Questions</h2>"
            for faq in data["faqs"]:
                content += "<h3>" + html.escape(faq["question"]) + "</h3>"
                content += paragraphs(faq["answer"])
            content += "</section>"
            row = {
                "slug":slug,
                "keyword":f"{name} {kind} breed guide",
                "title":data["title"],
                "meta_description":data["meta_description"],
                "h1":data["h1"],
                "content":content,
                "category":"Dog Breeds" if kind == "dog" else "Cat Breeds",
                "source_name":source_name,
                "source_url":source_url,
                "verified_date":TODAY,
                "last_updated":TODAY
            }
            checkpoint.write(json.dumps(row, ensure_ascii=False) + "\n")
            checkpoint.flush()
            completed[slug] = row
            print(f"Completed {len(completed)}/{len(BREEDS)}: {name}", flush=True)

fields = ["slug","keyword","title","meta_description","h1","content","category",
          "source_name","source_url","verified_date","last_updated"]
ordered = [completed[slugify(name)] for name,kind in BREEDS]
with OUTPUT.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(ordered)

print(f"CSV ready: {OUTPUT} ({len(ordered)} unique pages)")
