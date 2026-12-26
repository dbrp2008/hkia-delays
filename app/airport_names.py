"""Show "Taipei (TPE)" where the data only says "TPE".

Names come from OurAirports (https://ourairports.com/data/). To rebuild the
table, save their airports.csv as data/airports.csv and run:
    python -m app.airport_names
"""
import csv
import json
import re
from pathlib import Path

TABLE = Path(__file__).with_name("airport_names.json")
COORDS = Path(__file__).with_name("airport_coords.json")     # for the plane bar
SOURCE = Path("data/airports.csv")
RAW = Path("data/raw")

# The list names the town an airport stands in. Where people know it by another
# name, say that instead.
BETTER = {
    "TPE": "Taipei", "NRT": "Tokyo", "MNL": "Manila", "KUL": "Kuala Lumpur",
    "SZB": "Kuala Lumpur", "DWC": "Dubai", "LEJ": "Leipzig", "NGO": "Nagoya",
    "CRK": "Clark", "MXP": "Milan", "DPS": "Bali", "CDG": "Paris",
    "EMA": "East Midlands", "BRU": "Brussels", "LGG": "Liège", "DMM": "Dammam",
    "FRA": "Frankfurt", "HHN": "Frankfurt-Hahn", "CEB": "Cebu", "CJU": "Jeju",
    "CGN": "Cologne", "OKA": "Okinawa", "DNA": "Okinawa", "USM": "Koh Samui",
    "SDJ": "Sendai", "NMI": "Mumbai", "OTP": "Bucharest", "ILO": "Iloilo",
    "XNN": "Xining", "LXA": "Lhasa", "SPN": "Saipan", "GOX": "Goa",
    "SAW": "Istanbul", "OKO": "Tokyo", "UTP": "Pattaya", "OSN": "Osan",
    "RZE": "Rzeszów", "KRK": "Kraków", "LLW": "Lilongwe", "STN": "London",
    "ROR": "Palau", "BSL": "Basel", "HLD": "Hulunbuir", "HSA": "Turkistan",
}


def city(code, municipality):
    """"Shanghai (Pudong)" becomes "Shanghai"."""
    return BETTER.get(code) or re.split(r"[(,/]", municipality)[0].strip()


def load():
    return json.loads(TABLE.read_text(encoding="utf-8"))


def load_coords():
    return json.loads(COORDS.read_text(encoding="utf-8"))


def label(code, table):
    """"TPE" becomes "Taipei (TPE)". An unknown code is left as it is."""
    return f"{table[code]} ({code})" if code in table else code


def route(codes, direction, table):
    """Name the far end first: "Miami (MIA) via Anchorage (ANC)".

    codes are in the order flown, so a departure ends at the last one and an
    arrival starts at the first one.
    """
    names = [label(code, table) for code in codes]
    if len(names) < 2:
        return "".join(names)
    if direction == "departure":
        end, stops = names[-1], names[:-1]
    else:
        end, stops = names[0], names[1:]
    return f"{end} via {', '.join(stops)}"


def main():
    used = {code
            for path in RAW.glob("*/*.json")
            for block in json.loads(path.read_text(encoding="utf-8"))
            for flight in block["list"]
            for code in (flight.get("destination") or flight.get("origin") or [])}
    with SOURCE.open(encoding="utf-8") as file:
        rows = [row for row in csv.DictReader(file)
                if row["iata_code"] in used and row["type"] != "closed"]
    table = {row["iata_code"]: city(row["iata_code"], row["municipality"]) for row in rows}
    coords = {row["iata_code"]: [round(float(row["latitude_deg"]), 4), round(float(row["longitude_deg"]), 4)]
              for row in sorted(rows, key=lambda r: r["iata_code"])}
    COORDS.write_text(json.dumps(coords) + "\n", encoding="utf-8")
    table = {code: name for code, name in sorted(table.items()) if name}
    TABLE.write_text(json.dumps(table, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"saved {len(table)} of {len(used)} airport codes; missing {sorted(used - set(table))}")


if __name__ == "__main__":
    main()
