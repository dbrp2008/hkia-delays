"""Let people type a 3-letter airline code: "CPA 520" means "CX 520".

The pairs come from the saved flight files, where every flight number is listed
with its airline's 3-letter code. To rebuild the table after new airlines
appear:  python -m app.airline_codes
"""
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

TABLE = Path(__file__).with_name("airline_codes.json")
RAW = Path("data/raw")
SEEN_AT_LEAST = 3       # ignore pairs that turn up only once or twice


def build(flights):
    """flights: the "flight" lists from the files. Returns {"CPA": "CX", ...}."""
    seen = defaultdict(Counter)
    for numbers in flights:
        for entry in numbers:
            seen[entry["airline"]][entry["no"].split()[0]] += 1
    table = {}
    for code, prefixes in seen.items():
        prefix, times = prefixes.most_common(1)[0]
        if len(code) == 3 and len(prefix) == 2 and times >= SEEN_AT_LEAST:
            table[code] = prefix
    return dict(sorted(table.items()))


def two_letter(number, table):
    """Swap a known 3-letter code for the 2-letter one. number is normalised."""
    match = re.fullmatch(r"([A-Z]{3})(\d+[A-Z]?)", number)
    if match and match.group(1) in table:
        return table[match.group(1)] + match.group(2)
    return number


def load():
    return json.loads(TABLE.read_text(encoding="utf-8"))


def main():
    flights = (flight["flight"]
               for path in RAW.glob("*/*.json")
               for block in json.loads(path.read_text(encoding="utf-8"))
               for flight in block["list"])
    table = build(flights)
    TABLE.write_text(json.dumps(table, indent=1) + "\n", encoding="utf-8")
    print(f"saved {len(table)} airline codes")


if __name__ == "__main__":
    main()
