"""Which flight out takes the plane that comes back as a return flight?

Only for Hong Kong's own airlines; app/incoming.py covers visiting ones. The
airport's data doesn't say which aircraft flies what. return_pairs.json lists
what aircraft were really seen doing (app/return_pairs.py builds it). A return
that was never seen is guessed from its number: usually one above or below the
flight out, to the same city.
"""
import json
from datetime import date, datetime, timedelta
from pathlib import Path

from app.incoming import BASED_HERE
from app.position import HKG, distance_km

# pairs: {return: flight out} seen at least twice. once: seen a single time.
# varies: returns whose plane came from different flights.
KNOWN = json.loads(Path(__file__).with_name("return_pairs.json").read_text(encoding="utf-8"))

LATE_OUT = 60       # the flight out counts as late from this many minutes
LATE = 30
RECENT = 4          # days of the flight out sent to the page
SPEED = 850         # km/h, roughly, to work out which day the plane gets back
ON_GROUND = timedelta(hours=1)      # the least time to turn a plane round


def neighbour(flight_no, step):
    """"CX 883" and -1 gives "CX 882"."""
    code, number = flight_no.split()
    return f"{code} {int(number) + step:0{len(number)}d}"


def candidates(flight_no):
    """The flight numbers whose records are needed to answer for this return."""
    code, _, number = flight_no.partition(" ")
    if code not in BASED_HERE or not number.isdigit():
        return []
    wanted = [flight_no] + [neighbour(flight_no, step) for step in (-1, 1, 2)]
    seen = KNOWN["pairs"].get(flight_no) or KNOWN["once"].get(flight_no)
    return wanted + ([seen] if seen else [])


def find_flight_out(flight_no, outs, backs):
    """Returns (flight out, whether it is certain enough to say so), or None.

    outs and backs: {flight number: its latest record}, departures and arrivals.
    """
    for group, certain in (("pairs", True), ("once", False)):
        if flight_no in KNOWN[group]:
            out = KNOWN[group][flight_no]
            return (out, certain) if out in outs else None
    if flight_no in KNOWN["varies"]:
        return None
    taken = {*KNOWN["pairs"].values(), *KNOWN["once"].values()}

    def fits(out, back):
        """To the city the return comes from, and not already spoken for."""
        return (out in outs and out not in taken
                and outs[out]["places"][-1] == backs[back]["places"][0])

    before, after, further = (neighbour(flight_no, step) for step in (-1, 1, 2))
    if fits(before, flight_no):
        return before, False
    # The next number up belongs to the return after it, if there is one.
    if fits(after, flight_no) and not (further in backs and fits(after, further)):
        return after, False
    return None


def days_between(out, back, coords):
    """Days from the flight out leaving to the plane landing back, by the timetable.

    It is the fewest days that leave time to fly there, turn round and fly home.
    """
    city = coords.get(out["places"][-1])
    if not city:
        return None
    needed = timedelta(hours=2 * distance_km(HKG, city) / SPEED) + ON_GROUND
    day = date(2000, 1, 1)      # any day: only the clock times matter
    gap = datetime.combine(day, back["scheduled_time"]) - datetime.combine(day, out["scheduled_time"])
    return next((days for days in range(4) if gap + timedelta(days=days) >= needed), None)


def compare(back_rows, out_rows, lag):
    """How late the return was, split by whether the flight out had left late.

    back_rows: records of the return flight. out_rows: of the flight out.
    """
    out = {row["service_date"]: row for row in out_rows}
    counts = {"after_late": {"late": 0, "total": 0}, "otherwise": {"late": 0, "total": 0}}
    for row in back_rows:
        before = out.get(row["service_date"] - timedelta(days=lag))
        if row["delay_minutes"] is None or not before or before["delay_minutes"] is None:
            continue
        group = counts["after_late" if before["delay_minutes"] >= LATE_OUT else "otherwise"]
        group["total"] += 1
        group["late"] += row["delay_minutes"] >= LATE
    recent = {day.isoformat(): {"minutes": out[day]["delay_minutes"], "cancelled": out[day]["cancelled"]}
              for day in sorted(out)[-RECENT:]}
    return {"recent": recent, **counts}


def flown_out(rows, flight_no, coords):
    """What to say about the flight out for this return, or None if there is none.

    rows: records of the numbers from candidates(), both directions.
    """
    rows = sorted(rows, key=lambda r: (r["service_date"], r["scheduled_time"]))
    outs = {r["flight_no"]: r for r in rows if r["direction"] == "departure"}
    backs = {r["flight_no"]: r for r in rows if r["direction"] == "arrival"}
    if flight_no not in backs:
        return None
    found = find_flight_out(flight_no, outs, backs)
    if not found:
        return None
    number, checked = found
    days = KNOWN.get("days") or []
    lag = days_between(outs[number], backs[flight_no], coords)
    if lag is None:
        return None
    return {"flight_no": number, "places": outs[number]["places"], "checked": checked, "lag": lag,
            "seen": [days[0], days[-1]] if checked and days else None,
            **compare([r for r in rows if r["direction"] == "arrival" and r["flight_no"] == flight_no],
                      [r for r in rows if r["direction"] == "departure" and r["flight_no"] == number],
                      lag)}
