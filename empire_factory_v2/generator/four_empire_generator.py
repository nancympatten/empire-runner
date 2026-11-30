import os,csv,json,re,time,urllib.request,urllib.error
from pathlib import Path
from datetime import date

NICHES={
"air_quality":{
"title":"Air Quality Reference Hub",
"topic":"air quality, air pollutants, PM2.5, PM10, AQI interpretation, monitoring stations, health guidance and measurement concepts",
"source":"OpenAQ",
"url":"https://docs.openaq.org/"
},
"water_quality":{
"title":"Water Quality Data Hub",
"topic":"water quality indicators, pH, dissolved oxygen, turbidity, conductivity, water sampling, monitoring and interpretation",
"source":"USGS Water Data",
"url":"https://api.waterdata.usgs.gov/"
},
"country_statistics":{
"title":"Global Country Statistics",
"topic":"country demographics, population indicators, economic statistics, education, health, development and international statistical measures",
"source":"World Bank Data",
"url":"https://data.worldbank.org/"
},
"agriculture_statistics":{
"title":"World Agriculture Statistics",
"topic":"crop production, agricultural land, yields, irrigation, livestock, food production, farm indicators and agricultural statistics",
"source":"FAOSTAT",
"url":"https://www.fao.org/faostat/"
}
}
name=os.environ["EMPIRE_NICHE"]
cfg=NICHES[name]
target=int(os.getenv("TARGET_RECORDS","10000"))
batch=int(os.getenv("BATCH_SIZE","10"))
model=os.getenv("GEMINI_MODEL","gemini-2.5-flash")
out=Path(f"empire_factory_v2/datasets/{name}/data.csv")
out.parent.mkdir(parents=True,exist_ok=True)
fields=["slug","keyword","title","meta_description","h1","content","category","source_name","source_url","verified_date","last_updated","faq1_q","faq1_a","faq2_q","faq2_a","faq3_q","faq3_a","related_slugs"]
raw=os.getenv("GEMINI_KEYS_8","") or os.getenv("GEMINI_API_KEY","")
try:
    obj=json.loads(raw)
    keys=list(obj.values()) if isinstance(obj,dict) else obj if isinstance(obj,list) else [raw]
except Exception:
    keys=re.split(r"[,;\n]+",raw)
keys=list(dict.fromkeys(str(x).strip() for x in keys if str(x).strip()))
if not keys: raise SystemExit("No Gemini API keys configured.")
rows=[]; slugs=set(); keywords=set(); keypos=0
today=date.today().isoformat()
def log(s):
    print(f"[{name}] {s}",flush=True)
def clean_slug(s):
    s=re.sub(r"[^a-z0-9]+","-",str(s).lower()).strip("-")
    return s[:90].strip("-")
while len(rows)<target:
    count=min(batch,target-len(rows))
    prompt=f"""Create exactly {count} distinct, useful SEO reference-page records about {cfg['topic']}.
This is an educational reference website, NOT a live-data feed. Do not invent current measurements, rankings, country values, dates, statistics or numeric claims. Explain concepts, definitions, methods, interpretation, limitations and how readers can consult the official source.
Return ONLY a JSON array. Each object must have these keys:
keyword,title,meta_description,h1,content,category,faq1_q,faq1_a,faq2_q,faq2_a,faq3_q,faq3_a.
Make every keyword and page genuinely distinct, avoid near-duplicates and year-specific phrases. Content should contain 3-5 useful paragraphs separated by newline characters, be original and accurate. Titles <=70 chars; descriptions <=160 chars. Do not include HTML tags.
Already used keywords (avoid these): {json.dumps(list(keywords)[-150:])}
Create {count} new records now."""
    data=json.dumps({"contents":[{"parts":[{"text":prompt}]}],"generationConfig":{"responseMimeType":"application/json","temperature":0.35}}).encode()
    got=None
    for attempt in range(12):
        key=keys[keypos%len(keys)]; keypos+=1
        url=f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        req=urllib.request.Request(url,data=data,headers={"Content-Type":"application/json","x-goog-api-key":key})
        try:
            with urllib.request.urlopen(req,timeout=120) as r: response=json.loads(r.read())
            text=response["candidates"][0]["content"]["parts"][0]["text"]
            text=re.sub(r"^```(?:json)?\s*|\s*```$","",text.strip())
            got=json.loads(text)
            if isinstance(got,dict): got=got.get("records",got.get("pages",[]))
            if not isinstance(got,list): raise ValueError("Response is not a JSON list")
            break
        except Exception as e:
            log(f"Attempt {attempt+1}/12 failed: {type(e).__name__}: {e}")
            time.sleep(min(5*(attempt+1),45))
    if got is None: raise SystemExit("Gemini retries exhausted; workflow stopped.")
    accepted=0
    for item in got:
        if not isinstance(item,dict): continue
        kw=str(item.get("keyword","")).strip()
        slug=clean_slug(item.get("slug") or kw)
        if not kw or not slug or slug in slugs or kw.casefold() in keywords: continue
        required=["title","meta_description","h1","content"]
        if any(not str(item.get(k,"")).strip() for k in required): continue
        row={k:str(item.get(k,"")).strip() for k in fields}
        row.update(slug=slug,keyword=kw,source_name=cfg["source"],source_url=cfg["url"],verified_date=today,last_updated=today)
        rows.append(row); slugs.add(slug); keywords.add(kw.casefold()); accepted+=1
        if len(rows)>=target: break
    with out.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(rows)
    log(f"Checkpoint saved: {len(rows)}/{target}; accepted this batch: {accepted}")
    if accepted==0: time.sleep(3)
log(f"GENERATION COMPLETE: {len(rows)} unique records -> {out}")
