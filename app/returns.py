"""Which flight out takes the plane that comes back as a return flight?

Only for Hong Kong's own airlines; app/incoming.py covers visiting ones. The
data doesn't say which aircraft flies what, so this goes by flight number: the
return is usually one above or below the flight out, to the same city. Pairs
checked by aircraft registration are listed in CHECKED, including ones that
break the rule. Everything else is only "likely".
"""
from datetime import date, datetime, timedelta

from app.incoming import BASED_HERE
from app.position import HKG, distance_km

# return flight: flight out. The same aircraft flew both on every day looked at,
# about a week up to 27 December 2026. An airline can change this at any time.
CHECKED = {
    "CX 883": "CX 882",
    "CX 885": "CX 884",
    "CX 252": "CX 251",
    "CX 873": "CX 872",
    "CX 110": "CX 111",
    "CX 421": "CX 420",
    "CX 451": "CX 504",     # comes home from Tokyo through Taipei
    "CX 327": "CX 328",
    "UO 173": "UO 172",
    "HX 231": "HX 232",
    "HB 867": "HB 866",
}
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
    return wanted + ([CHECKED[flight_no]] if flight_no in CHECKED else [])


def find_flight_out(flight_no, outs, backs):
    """Returns (flight out, whether it was checked), or None.

    outs and backs: {flight number: its latest record}, departures and arrivals.
    """
    if flight_no in CHECKED:
        return (CHECKED[flight_no], True) if CHECKED[flight_no] in outs else None

    def fits(out, back):
        """To the city the return comes from, and not already spoken for."""
        return (out in outs and out not in CHECKED.values()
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
    lag = days_between(outs[number], backs[flight_no], coords)
    if lag is None:
        return None
    return {"flight_no": number, "places": outs[number]["places"], "checked": checked, "lag": lag,
            **compare([r for r in rows if r["direction"] == "arrival" and r["flight_no"] == flight_no],
                      [r for r in rows if r["direction"] == "departure" and r["flight_no"] == number],
                      lag)}
