import csv, os, re
from pathlib import Path
from datetime import date
from itertools import product

TARGET = int(os.getenv("TARGET_RECORDS", "10000"))
NICHE = os.getenv("EMPIRE_NICHE", "air_quality")

countries = """Afghanistan Albania Algeria Argentina Armenia Australia Austria Azerbaijan Bahrain Bangladesh Belarus Belgium Belize Benin Bhutan Bolivia Botswana Brazil Bulgaria Cambodia Cameroon Canada Chile China Colombia Costa Rica Croatia Cuba Cyprus Czech Republic Denmark Dominican Republic Ecuador Egypt Estonia Ethiopia Fiji Finland France Georgia Germany Ghana Greece Guatemala Honduras Hungary Iceland India Indonesia Iran Iraq Ireland Israel Italy Jamaica Japan Jordan Kazakhstan Kenya Kuwait Laos Latvia Lebanon Lithuania Luxembourg Madagascar Malawi Malaysia Maldives Mali Malta Mexico Mongolia Morocco Mozambique Myanmar Namibia Nepal Netherlands New Zealand Nicaragua Niger Nigeria North Macedonia Norway Oman Pakistan Panama Papua New Guinea Paraguay Peru Philippines Poland Portugal Qatar Romania Russia Rwanda Saudi Arabia Senegal Serbia Singapore Slovakia Slovenia Somalia South Africa South Korea Spain Sri Lanka Sudan Sweden Switzerland Syria Taiwan Tajikistan Tanzania Thailand Tunisia Turkey Uganda Ukraine United Arab Emirates United Kingdom United States Uruguay Uzbekistan Venezuela Vietnam Yemen Zambia Zimbabwe""".split()

cities = """Delhi Mumbai Kolkata Chennai Bengaluru Hyderabad Pune Ahmedabad Jaipur Lucknow Dhaka Karachi Lahore Kathmandu Colombo Bangkok Jakarta Manila Hanoi Beijing Shanghai Tokyo Seoul Singapore Kuala Lumpur Bangkok Sydney Melbourne Auckland London Paris Berlin Madrid Rome Amsterdam Brussels Vienna Warsaw Prague Budapest Athens Istanbul Cairo Lagos Nairobi Johannesburg Accra Addis Ababa New York Los Angeles Chicago Houston Toronto Vancouver Mexico City Sao Paulo Buenos Aires Santiago Lima Bogota Moscow Dubai Riyadh Doha Tehran Baghdad Kabul""".split()

configs = {
"air_quality": {
"title":"Air Quality Reference Hub",
"desc":"Explore air quality indicators, pollutants and monitoring concepts.",
"source":"OpenAQ Documentation","url":"https://docs.openaq.org/",
"subjects":"PM2.5 PM10 particulate matter nitrogen dioxide NO2 ozone O3 sulfur dioxide SO2 carbon monoxide CO AQI air quality index air pollution exposure ambient pollution fine particles coarse particles ground level ozone pollution monitoring air sensors emissions air quality standards indoor air quality outdoor air quality dust smoke wildfire smoke traffic pollution industrial emissions atmospheric particles pollution levels air monitoring stations air quality health indicators".split(),
"places":cities+countries,
"metrics":"meaning measurement sources monitoring interpretation health context comparison data quality".split()
},
"water_quality": {
"title":"Water Quality Data Hub",
"desc":"Explore water quality indicators, measurements and monitoring concepts.",
"source":"USGS Water Data","url":"https://api.waterdata.usgs.gov/",
"subjects":"pH dissolved oxygen turbidity conductivity salinity nitrate phosphate chloride fluoride arsenic lead mercury bacteria E coli coliform water temperature total dissolved solids TDS hardness alkalinity ammonia phosphorus sediment contaminants groundwater surface water drinking water wastewater river water lake water freshwater ocean water nutrients microplastics".split(),
"places":cities+countries,
"metrics":"meaning measurement monitoring standards interpretation testing sources treatment safety sampling".split()
},
"country_statistics": {
"title":"Global Country Statistics",
"desc":"Explore country statistics and international development indicators.",
"source":"World Bank Data","url":"https://data.worldbank.org/",
"subjects":"population GDP GDP per capita inflation unemployment life expectancy literacy school enrollment poverty exports imports public debt internet users electricity access urban population rural population birth rate death rate fertility rate health expenditure education expenditure CO2 emissions renewable energy access to water employment labor force trade balance economic growth agricultural employment industry services population density infant mortality maternal health".split(),
"places":countries,
"metrics":"indicator overview meaning measurement trends comparison data sources methodology development".split()
},
"agriculture_statistics": {
"title":"World Agriculture Statistics",
"desc":"Explore global agriculture indicators, crops and food production statistics.",
"source":"FAOSTAT","url":"https://www.fao.org/faostat/",
"subjects":"wheat rice maize corn barley oats soybean soybeans cotton sugarcane coffee cocoa tea potatoes tomatoes onions cassava millet sorghum bananas apples oranges grapes poultry cattle beef milk eggs pork fish aquaculture fertilizer irrigation farmland crop yield food production agricultural land harvested area livestock".split(),
"places":countries,
"metrics":"production yield harvested area cultivation trade exports imports consumption price acreage productivity overview trends".split()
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
