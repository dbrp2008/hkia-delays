"""The chance that a flight is 30+ minutes late.

Two estimates, both just counting past flights:
- the flight's own record, leaning on the airline's when the record is short
- for a departure with a known incoming flight: what happened before when the
  incoming one left it that much time on the ground

app/check_chance.py tests both on days they haven't seen. To rebuild the table
of what happens to all departures at each time on the ground:
    python -m app.chance
"""
import json
from bisect import bisect_right
from datetime import datetime
from pathlib import Path

TABLE = Path(__file__).with_name("chance_bands.json")

PRIOR = 10      # a record is blended with this many "typical" flights
LATE = 30
# Minutes between the incoming flight arriving and the departure's scheduled
# time, cut into: under 0, 0-29, 30-44, 45-59, 60-89, 90 or more.
EDGES = (0, 30, 45, 60, 90)


def shrunk(late, total, typical):
    """late out of total, pulled towards the typical rate when total is small."""
    return (late + PRIOR * typical) / (total + PRIOR)


def band(minutes_left):
    return bisect_right(EDGES, minutes_left)


def time_left(arrival, departure):
    """Minutes the plane had on the ground, going by when it really arrived."""
    out = datetime.combine(departure["service_date"], departure["scheduled_time"])
    due_in = datetime.combine(arrival["service_date"], arrival["scheduled_time"])
    return (out - due_in).total_seconds() / 60 - arrival["delay_minutes"]


def base_chance(flight, airline, everyone):
    """Each is (late, total): this flight, its airline, and all flights like it."""
    typical = everyone[0] / everyone[1] if everyone[1] else 0
    return shrunk(*flight, shrunk(*airline, typical))


def never_rising(chances):
    """More time on the ground should never mean a higher chance.

    A group with only a few flights can come out higher than the one with less
    time. Those neighbours are then both given their average, and so on until
    nothing rises. Each group counts equally in the average.
    """
    blocks = []                         # [average, how many groups]
    for chance in chances:
        blocks.append([chance, 1])
        while len(blocks) > 1 and blocks[-1][0] > blocks[-2][0]:
            (high, high_n), (low, low_n) = blocks.pop(), blocks.pop()
            blocks.append([(high * high_n + low * low_n) / (high_n + low_n), high_n + low_n])
    return [average for average, n in blocks for _ in range(n)]


def band_chances(own, base, everyone):
    """One chance for each band of time on the ground.

    own: (late, total) per band for this flight. everyone: the same for all
    matched departures. base: the flight's chance when nothing else is known.
    """
    return never_rising([shrunk(*mine, shrunk(*all_flights, base))
                         for mine, all_flights in zip(own, everyone)])


def load():
    return json.loads(TABLE.read_text(encoding="utf-8"))


def main():
    from app.check_chance import flights, matched_departures

    counts = [[0, 0] for _ in range(len(EDGES) + 1)]
    for row in matched_departures(flights()):
        which = counts[band(row["left"])]
        which[0] += row["delay_minutes"] >= LATE
        which[1] += 1
    TABLE.write_text(json.dumps(counts) + "\n", encoding="utf-8")
    print("late, total for each band:", counts)


if __name__ == "__main__":
    main()
