"""Which arrival probably brings the plane for a departure?

The data doesn't say which aircraft flies what, so this is inferred from the
timetable: a visiting airline's plane lands from a city, waits on the ground,
then flies back to it. Flight numbers aren't used, because airlines number
their pairs differently (Thai: 638 then 639, Emirates: 382 then 383).
"""
from collections import Counter, defaultdict
from datetime import datetime, timedelta

# Airlines based in Hong Kong can send a plane anywhere next, so don't guess.
BASED_HERE = {"CX", "UO", "HX", "HB"}
MIN_TURN = timedelta(minutes=40)    # too little time to be the same plane
MAX_GROUND = timedelta(hours=14)    # covers planes that stay overnight
MIN_PAIRS = 10                      # days needed before naming a flight
MIN_SHARE = 0.7                     # it must be the match on most days
LATE = 30


def scheduled(row):
    return datetime.combine(row["service_date"], row["scheduled_time"])


def pair(rows):
    """Match each departure to one arrival. Returns [(arrival, departure)].

    rows: passenger flights of one airline, both directions.
    """
    waiting = defaultdict(list)     # city: arrivals not yet matched, oldest first
    pairs = []
    for row in sorted(rows, key=lambda r: (scheduled(r), r["direction"] != "arrival")):
        if row["direction"] == "arrival":
            waiting[row["places"][-1]].append(row)      # last stop before Hong Kong
            continue
        planes = waiting[row["places"][0]]              # first stop after Hong Kong
        for i in range(len(planes) - 1, -1, -1):        # most recent arrival first
            ground = scheduled(row) - scheduled(planes[i])
            if MIN_TURN <= ground <= MAX_GROUND:
                pairs.append((planes.pop(i), row))
                break
    return pairs


def incoming(rows, flight_no):
    """What to say about the plane for this departure, or None if unsure."""
    if flight_no.split()[0] in BASED_HERE:
        return None
    pairs = [(a, d) for a, d in pair(rows) if d["flight_no"] == flight_no]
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
        "place": latest_arrival["places"][-1],
        "scheduled": latest_arrival["scheduled_time"].strftime("%H:%M"),
        "ground_minutes": round((scheduled(latest_departure) - scheduled(latest_arrival)).total_seconds() / 60),
        "after_late": {"late": 0, "total": 0},      # incoming was 30+ late
        "otherwise": {"late": 0, "total": 0},
    }
    for arrival, departure in matched:
        if arrival["delay_minutes"] is None or departure["delay_minutes"] is None:
            continue
        group = result["after_late" if arrival["delay_minutes"] >= LATE else "otherwise"]
        group["total"] += 1
        group["late"] += departure["delay_minutes"] >= LATE
    return result
