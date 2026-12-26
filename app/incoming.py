"""Which arrival probably brings the plane for a departure?

The data doesn't say which aircraft flies what, so this is inferred from the
timetable: a visiting airline's plane lands from a city, waits on the ground,
then flies back to it. Airlines number their pairs differently (Thai: 638 then
639, Emirates: 382 then 383), so different numbers are matched by city and time.
"""
from collections import Counter, defaultdict
from datetime import datetime, timedelta

from app.chance import EDGES, band, time_left

# Airlines based in Hong Kong can send a plane anywhere next, so don't guess.
BASED_HERE = {"CX", "UO", "HX", "HB"}
MIN_TURN = timedelta(minutes=40)    # too little time to be the same plane
MAX_GROUND = timedelta(hours=14)    # covers planes that stay overnight
MIN_PAIRS = 10                      # days needed before naming a flight
MIN_SHARE = 0.7                     # it must be the match on most days
MIN_THROUGH = 3                     # times before calling a flight a through flight
LATE = 30


def scheduled(row):
    return datetime.combine(row["service_date"], row["scheduled_time"])


def pair(rows):
    """Match each departure to one arrival. Returns [(arrival, departure)].

    rows: passenger flights of one airline, both directions.
    A flight that carries on under the same number (UA 152 flies Los Angeles,
    Hong Kong, Ho Chi Minh City) is matched first. The rest are matched by city.
    """
    ordered = sorted(rows, key=lambda r: (scheduled(r), r["direction"] != "arrival"))
    through = match(ordered, lambda r: r["flight_no"], lambda r: r["flight_no"])
    used = {id(row) for found in through for row in found}
    others = [r for r in ordered if id(r) not in used]
    # A plane arrives from its last stop and leaves for its first one.
    return through + match(others, lambda r: r["places"][-1], lambda r: r["places"][0])


def match(ordered, arrival_key, departure_key):
    """Give each departure the latest unused arrival with the same key."""
    waiting = defaultdict(list)     # key: arrivals not yet matched, oldest first
    pairs = []
    for row in ordered:
        if row["direction"] == "arrival":
            waiting[arrival_key(row)].append(row)
            continue
        planes = waiting[departure_key(row)]
        for i in range(len(planes) - 1, -1, -1):        # most recent arrival first
            ground = scheduled(row) - scheduled(planes[i])
            if MIN_TURN <= ground <= MAX_GROUND:
                pairs.append((planes.pop(i), row))
                break
    return pairs

def through(rows):
    """Does this number fly in and then carry on? Returns the latest such pair.

    rows: every record of one flight number, both directions. Returns
    (arrival, departure), or None. It has to happen on most days, but only
    MIN_THROUGH times, so weekly flights are still picked up.
    """
    ordered = sorted(rows, key=lambda r: (scheduled(r), r["direction"] != "arrival"))
    pairs = match(ordered, lambda r: r["flight_no"], lambda r: r["flight_no"])
    departures = sum(r["direction"] == "departure" for r in rows)
    if len(pairs) < MIN_THROUGH or len(pairs) < MIN_SHARE * departures:
        return None
    return pairs[-1]


def incoming(rows, flight_no):
    """What to say about the plane for this departure, or None if unsure."""
    if flight_no.split()[0] in BASED_HERE:
        return None
    pairs = [(a, d) for a, d in pair(rows) if d["flight_no"] == flight_no]
    pairs.sort(key=lambda p: scheduled(p[1]))       # oldest first
    if not pairs:
        return None
    name, days = Counter(a["flight_no"] for a, _ in pairs).most_common(1)[0]
    flown = sum(1 for r in rows if r["direction"] == "departure" and r["flight_no"] == flight_no)
    if days < MIN_PAIRS or days < MIN_SHARE * flown:
        return None

    matched = [(a, d) for a, d in pairs if a["flight_no"] == name]
    latest_arrival, latest_departure = matched[-1]
    result = {
        "flight_no": name,
        "places": latest_arrival["places"],
        "scheduled": latest_arrival["scheduled_time"].strftime("%H:%M"),
        "ground_minutes": round((scheduled(latest_departure) - scheduled(latest_arrival)).total_seconds() / 60),
        "after_late": {"late": 0, "total": 0},      # incoming was 30+ late
        "otherwise": {"late": 0, "total": 0},
        "bands": [[0, 0] for _ in range(len(EDGES) + 1)],   # late, total by time on the ground
    }
    for arrival, departure in pairs:
        if arrival["delay_minutes"] is None or departure["delay_minutes"] is None:
            continue
        counts = result["bands"][band(time_left(arrival, departure))]
        counts[0] += departure["delay_minutes"] >= LATE
        counts[1] += 1
    for arrival, departure in matched:
        if arrival["delay_minutes"] is None or departure["delay_minutes"] is None:
            continue
        group = result["after_late" if arrival["delay_minutes"] >= LATE else "otherwise"]
        group["total"] += 1
        group["late"] += departure["delay_minutes"] >= LATE
    return result
