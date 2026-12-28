"""Show "United Airlines" where the data only says "UAL".

Names come from Wikidata (https://www.wikidata.org), whose data is free to
reuse. To rebuild the table after new airlines appear:
    python -m app.airline_names
"""
import csv
import io
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from app.airline_codes import load as load_codes

TABLE = Path(__file__).with_name("airline_names.json")
SOURCE = "https://query.wikidata.org/sparql"

# Everything that has one of these 3-letter (ICAO) codes. P230 is the ICAO code,
# P229 the 2-letter (IATA) one and P576 the date it closed.
QUERY = """
SELECT ?icao ?iata ?ended ?links ?name WHERE {
  VALUES ?icao { %s }
  ?airline wdt:P230 ?icao ;
           wikibase:sitelinks ?links ;
           rdfs:label ?name .
  FILTER(LANG(?name) = "en")
  OPTIONAL { ?airline wdt:P229 ?iata }
  OPTIONAL { ?airline wdt:P576 ?ended }
}
"""

# Airlines the query finds no name for. They are kept here rather than typed into
# the JSON file, which a rebuild overwrites.
BY_HAND = {
    "ADB": "Antonov Airlines",
    "ADZ": "Compass Cargo Airlines",
    "ATG": "Aerotranscargo",
    "CGS": "SolitAir",
    "CMS": "CAMEX Airlines",
    "DKH": "Juneyao Air",
    "FGO": "FTL Airlines",
    "FKH": "Fly Khiva",
    "HGB": "Greater Bay Airlines",
    "HKC": "Hong Kong Air Cargo",
    "IGA": "SkyTaxi",
    "IGT": "Georgian Airlines",
    "KXP": "MJets Air",
    "LOL": "Easy Charter",
    "MYU": "My Indo Airlines",
    "PXA": "Pecotox Air",
    "RCR": "Romcargo Airlines",
    "SGA": "Sky Guard",
    "SPQ": "Sun PhuQuoc Airways",
    "TVR": "Terra Avia",
    "WCM": "World Cargo Airlines",
    "XKY": "Skyway Airlines",
}


def pick(rows, codes):
    """One name for each code, or none if unsure.

    Codes get reused, so a match must still be trading and have the same 2-letter
    code as the flights do. If two are left, the one with more Wikipedia pages wins.
    rows: Wikidata's matches, as text. codes: {"UAL": "UA", ...}.
    """
    best = {}
    for row in rows:
        code = row["icao"]
        if row["ended"] or row["iata"] != codes.get(code):
            continue
        if code not in best or int(row["links"]) > best[code][0]:
            best[code] = (int(row["links"]), row["name"])
    return {code: name for code, (_, name) in sorted(best.items())}


def load():
    """{"UAL": "United Airlines", ...}: the saved table plus BY_HAND."""
    saved = json.loads(TABLE.read_text(encoding="utf-8")) if TABLE.exists() else {}
    return {**saved, **BY_HAND}


def main():
    codes = load_codes()
    wanted = " ".join(f'"{code}"' for code in codes)
    request = Request(SOURCE + "?" + urlencode({"query": QUERY % wanted}),
                      headers={"User-Agent": "hkia-delays/1.0", "Accept": "text/csv"})
    with urlopen(request, timeout=60) as response:
        reply = response.read()
    table = pick(csv.DictReader(io.StringIO(reply.decode("utf-8"))), codes)
    TABLE.write_text(json.dumps(table, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"downloaded {len(reply)} bytes; saved {len(table)} of {len(codes)} names")
    named = load()
    print("no name for:", ", ".join(f"{code} ({codes[code]})" for code in codes if code not in named))


if __name__ == "__main__":
    main()
