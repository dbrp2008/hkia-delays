"""Save past weather reports for Hong Kong airport (station VHHH).

Source: Iowa Environmental Mesonet. Run:  python -m app.weather
"""
import csv
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from collect import DAYS_BACK, HKT

OUT = Path("data/weather/VHHH.csv")
URL = "https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?"


def address(first, last):
    """first and last are dates. The service stops at the start of the end day."""
    end = last + timedelta(days=1)
    return URL + urlencode([
        ("station", "VHHH"),
        ("data", "sknt"), ("data", "gust"), ("data", "vsby"), ("data", "wxcodes"),
        ("year1", first.year), ("month1", first.month), ("day1", first.day),
        ("year2", end.year), ("month2", end.month), ("day2", end.day),
        ("tz", "Asia/Hong_Kong"), ("format", "onlycomma"), ("missing", "empty"),
        ("report_type", 3), ("report_type", 4),     # routine and special reports
    ])


def main():
    today = datetime.now(HKT).date()
    first, last = today - timedelta(days=DAYS_BACK), today
    request = Request(address(first, last), headers={"User-Agent": "hkia-delays/1.0"})
    with urlopen(request, timeout=120) as response:
        text = response.read().decode("utf-8")
    rows = list(csv.DictReader(text.splitlines()))
    if not rows or "valid" not in rows[0]:
        raise SystemExit(f"Unexpected reply: {text[:200]}")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(f"saved {len(rows)} reports, {rows[0]['valid']} to {rows[-1]['valid']}, "
          f"{OUT.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
