"""Save every HKIA flight day the airport still offers, one JSON file per day and feed.

Covers passenger and cargo flights, departures and arrivals.

Run it again any time: days already saved are skipped, so it also fills gaps.
"""
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

URL = ("https://www.hongkongairport.com/flightinfo-rest/rest/flights/past"
       "?date={}&lang=en&cargo={}&arrival={}")
FEEDS = {                # folder name: (cargo, arrival)
    "passenger-departures": ("false", "false"),
    "passenger-arrivals": ("false", "true"),
    "cargo-departures": ("true", "false"),
    "cargo-arrivals": ("true", "true"),
}
HKT = timezone(timedelta(hours=8))
DAYS_BACK = 91          # the airport's limit
PAUSE_SECONDS = 2       # be polite to their server
OUT = Path("data/raw")


def fetch(day, cargo, arrival):
    # The airport's server refused Python's default User-Agent, so give our name.
    request = Request(URL.format(day, cargo, arrival),
                      headers={"User-Agent": "hkia-delays/1.0"})
    with urlopen(request, timeout=30) as response:
        return json.load(response)


def has_day(data, day):
    """True if the reply really holds flights for this day."""
    return isinstance(data, list) and any(
        block.get("date") == day and block.get("list") for block in data
    )


def save(feed, day):
    """Download one day of one feed. Writes the file only if the reply is good."""
    data = fetch(day, *FEEDS[feed])
    if not has_day(data, day):
        raise ValueError(f"no flights in reply: {str(data)[:120]}")
    path = OUT / feed / f"{day}.json"
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def main():
    for feed in FEEDS:
        (OUT / feed).mkdir(parents=True, exist_ok=True)
    today = datetime.now(HKT).date()
    saved, failed = 0, []

    # Oldest first, because those days disappear first.
    # Stops 2 days ago, so flights that finished after midnight have their final time.
    for back in range(DAYS_BACK, 1, -1):
        day = (today - timedelta(days=back)).isoformat()
        for feed in FEEDS:
            if (OUT / feed / f"{day}.json").exists():
                continue
            try:
                save(feed, day)
                saved += 1
                print("saved", day, feed)
            except (HTTPError, URLError, TimeoutError, ValueError) as error:
                failed.append((day, feed))
                print("FAILED", day, feed, error)
            time.sleep(PAUSE_SECONDS)

    print(f"{saved} saved, {len(failed)} failed")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
