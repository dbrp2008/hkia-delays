"""Find out which flight out each return flight really takes its plane from.

Run from the project folder, naming whole days (UTC) to look at:
    python -m app.return_pairs 2026-12-23 2026-12-24 2026-12-25 2026-12-26

adsb.lol publishes everything its receivers heard each day, about 3 GB a day
(Open Database License): https://github.com/adsblol/globe_history_2026
This reads it as it downloads, keeps only the flight numbers Hong Kong planes
used (in data/adsb/, so a day is only downloaded once), and writes
app/return_pairs.json. Run it again when airlines change their schedules.
"""
import io
import json
import os
import re
import sys
import tarfile
import time
import zlib
from collections import Counter, defaultdict
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "adsb"
PAIRS = Path(__file__).with_name("return_pairs.json")
SOURCE = "https://github.com/adsblol/globe_history_{year}"
# What a plane transmits -> the code on the ticket.
AIRLINES = {"CPA": "CX", "HKE": "UO", "CRK": "HX", "HGB": "HB"}
HONG_KONG_PLANE = re.compile(rb'"r"\s*:\s*"(B-[HKL][A-Z]{2})"')
SAME_FLIGHT = 6 * 3600      # the same number again within this is the same flight
LONGEST_STAY = 40 * 3600    # between flying out and starting back
SURE = 0.75                 # share of sightings that must agree
# Checked by hand where the days read could not settle it. Shown as "likely".
# CX 365: a cancellation on 26 December 2026 broke the pattern; on the five days
# before it, its plane had flown out as CX 364 the evening before.
BY_HAND = {"CX 365": "CX 364"}


class Download(io.RawIOBase):
    """The two halves of a day's archive as one file, resuming if the line drops."""

    def __init__(self, day):
        year, tag = day[:4], f"v{day.replace('-', '.')}-planes-readsb-prod-0"
        self.parts = [f"{SOURCE.format(year=year)}/releases/download/{tag}/{tag}.tar.{part}"
                      for part in ("aa", "ab")]
        self.at, self.size, self.reply = 0, None, None    # position in the current half

    def readable(self):
        return True

    def readinto(self, buffer):
        failures = 0
        while self.parts:
            try:
                if self.reply is None:
                    headers = {"User-Agent": "hkia-delays/1.0"}
                    if self.at:
                        headers["Range"] = f"bytes={self.at}-"
                    self.reply = urlopen(Request(self.parts[0], headers=headers), timeout=60)
                    if not self.at:
                        self.size = int(self.reply.headers["Content-Length"])
                    elif self.reply.status != 206:
                        raise OSError("the server would not resume")
                got = self.reply.read(len(buffer))
                if got:
                    buffer[:len(got)] = got
                    self.at += len(got)
                    return len(got)
                if self.at < self.size:
                    raise OSError("the connection closed early")
                self.parts.pop(0)
                self.reply, self.at = None, 0
            except OSError:
                failures += 1
                if failures > 30:
                    raise
                self.reply = None
                time.sleep(10)
        return 0


def segments(trace):
    """[[callsign, first heard, last heard]] in the order one plane used them."""
    found, current = [], None
    for point in trace["trace"]:
        details = point[8] if len(point) > 8 else None
        if details and details.get("flight"):
            current = details["flight"].strip()
        if not current:
            continue
        when = round(trace["timestamp"] + point[0])
        if found and found[-1][0] == current:
            found[-1][2] = when
        else:
            found.append([current, when, when])
    return found


def read_day(day):
    """{registration: segments} for Hong Kong planes, downloading it if needed."""
    saved = CACHE / f"{day}.json"
    if saved.exists():
        return json.loads(saved.read_text(encoding="utf-8"))
    planes = {}
    with tarfile.open(fileobj=io.BufferedReader(Download(day), 1 << 20), mode="r|") as archive:
        for member in archive:
            if "trace_full_" not in member.name:
                continue
            raw = archive.extractfile(member).read()
            zipped = raw[:2] == b"\x1f\x8b"
            # Look at the start only, to skip other countries' planes quickly.
            start = zlib.decompressobj(31).decompress(raw, 600) if zipped else raw[:600]
            match = HONG_KONG_PLANE.search(start)
            if match:
                data = zlib.decompress(raw, 31) if zipped else raw
                planes[match.group(1).decode()] = segments(json.loads(data))
    CACHE.mkdir(parents=True, exist_ok=True)
    saved.write_text(json.dumps(planes), encoding="utf-8")
    return planes


def flights(days):
    """{registration: [[callsign, first, last]]} across several days, oldest first."""
    joined = defaultdict(list)
    for planes in days:
        for plane, parts in planes.items():
            joined[plane] += parts
    for plane, parts in joined.items():
        merged = []
        for callsign, first, last in sorted(parts, key=lambda p: p[1]):
            if merged and merged[-1][0] == callsign and first - merged[-1][2] < SAME_FLIGHT:
                merged[-1][2] = last
            else:
                merged.append([callsign, first, last])
        joined[plane] = merged
    return joined


def sightings(planes, departures, arrivals):
    """{return flight: Counter of the flights out its plane came back from}.

    planes: from flights(). departures, arrivals: {flight number: city}.
    """
    known = {}
    for number in [*departures, *arrivals]:
        code, _, digits = number.partition(" ")
        if digits.isdigit():
            known[code, int(digits)] = number

    def number_of(callsign):
        match = re.fullmatch(r"(CPA|HKE|CRK|HGB)0*(\d+)", callsign)
        return match and known.get((AIRLINES[match[1]], int(match[2])))

    seen = defaultdict(Counter)
    for legs in planes.values():
        for before, after in zip(legs, legs[1:]):
            out, back = number_of(before[0]), number_of(after[0])
            if (out in departures and arrivals.get(back) == departures[out]
                    and out.split()[0] == back.split()[0]      # a plane doesn't change airline
                    and 0 <= after[1] - before[2] < LONGEST_STAY):
                seen[back][out] += 1
    return seen


def decide(seen):
    """Sort the sightings into what can be said about each return."""
    result = {"pairs": {}, "once": {}, "varies": []}
    for back, outs in sorted(seen.items()):
        out, times = outs.most_common(1)[0]
        if times >= 2 and times >= SURE * sum(outs.values()):
            result["pairs"][back] = out
        elif sum(outs.values()) == 1:
            result["once"][back] = out
        else:
            result["varies"].append(back)
    return result


def add_by_hand(result):
    """Put BY_HAND in, unless the data has since confirmed a pair by itself."""
    for back, out in BY_HAND.items():
        if back not in result["pairs"]:
            result["once"][back] = out
            if back in result["varies"]:
                result["varies"].remove(back)
    return result


def cities():
    """({flight out: city}, {return: city}) for Hong Kong's airlines, from our records."""
    from dotenv import load_dotenv

    from app.load import connect

    load_dotenv(ROOT / ".env")
    db = connect(os.environ["DATABASE_URL"].strip())
    try:
        db.run("BEGIN READ ONLY")
        rows = db.run(
            "SELECT direction, flight_no, places FROM flights WHERE NOT is_cargo "
            "AND split_part(flight_no, ' ', 1) = ANY(:codes) "
            "AND service_date > (SELECT max(service_date) FROM flights) - 14 "
            "ORDER BY service_date", codes=list(AIRLINES.values()))
        db.run("ROLLBACK")
    finally:
        db.close()
    departures = {number: places[-1] for direction, number, places in rows if direction == "departure"}
    arrivals = {number: places[0] for direction, number, places in rows if direction == "arrival"}
    return departures, arrivals


def main():
    days = sys.argv[1:]
    if not days or not all(re.fullmatch(r"\d{4}-\d\d-\d\d", day) for day in days):
        sys.exit("Name the days to read, such as 2026-12-26")
    read = []
    for day in days:
        print(f"reading {day}", flush=True)
        read.append(read_day(day))
    departures, arrivals = cities()
    result = add_by_hand(decide(sightings(flights(read), departures, arrivals)))
    PAIRS.write_text(json.dumps({
        "source": SOURCE.format(year=days[0][:4]) + " (Open Database License 1.0)",
        "days": days, **result}, indent=1) + "\n", encoding="utf-8")
    print({name: len(found) for name, found in result.items()})


if __name__ == "__main__":
    main()
