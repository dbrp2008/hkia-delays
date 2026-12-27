"""Test the delay chances on days they haven't seen.

Run:  python -m app.check_chance   (needs the saved flight files)

Each prediction uses only flights from at least 2 days earlier. The incoming
flight test uses when it really arrived, so live results, which start from the
airport's estimate, will be somewhat worse.
"""
import random
from collections import defaultdict
from datetime import datetime, timedelta

from app.chance import EDGES, LATE, band, band_chances, shrunk, time_left
from app.incoming import BASED_HERE, pair
from app.load import COLUMNS, read_files

WARM_UP_DAYS = 30
TEST_DAYS = 21          # the last days, only looked at once a method is picked
LAG = timedelta(days=2)


def flights():
    columns = COLUMNS.split(", ")
    rows = [dict(zip(columns, values)) for values, _ in read_files().values()]
    for row in rows:
        row["at"] = datetime.combine(row["service_date"], row["scheduled_time"])
    return sorted(rows, key=lambda r: r["at"])


class Record:
    """Late and total counts for anything we group by."""

    def __init__(self):
        self.counts = defaultdict(lambda: [0, 0])

    def add(self, key, late):
        self.counts[key][0] += late
        self.counts[key][1] += 1

    def get(self, key):
        return self.counts.get(key, (0, 0))

    def rate(self, key, typical):
        return shrunk(*self.get(key), typical)


def walk(rows):
    """Go day by day. Yield (day, today's rows, records of everything 2+ days older)."""
    by_day = defaultdict(list)
    for row in rows:
        by_day[row["service_date"]].append(row)
    days = sorted(by_day)
    record, added = Record(), 0
    for number, day in enumerate(days):
        while days[added] <= day - LAG:
            for row in by_day[days[added]]:
                yield_key(record, row)
            added += 1
        if number >= WARM_UP_DAYS:
            yield day, by_day[day], record


def yield_key(record, row):
    """File one finished flight under everything it helps to predict."""
    late = row["delay_minutes"] >= LATE
    record.add(("flight", row["flight_no"]), late)
    record.add(("airline", row["airline"]), late)
    record.add("all", late)
    if "left" in row:
        which = band(row["left"])
        record.add(("band", which), late)
        record.add(("flight band", row["flight_no"], which), late)
        was_late = row["incoming_delay"] >= LATE
        record.add(("after", was_late), late)
        record.add(("flight after", row["flight_no"], was_late), late)


def from_record(record, row):
    everyone = record.get("all")[0] / record.get("all")[1]
    airline = record.rate(("airline", row["airline"]), everyone)
    return record.rate(("flight", row["flight_no"]), airline)


def brier(results):
    """Mean squared gap between the chance given and what happened. Lower is better."""
    return sum((p - late) ** 2 for _, p, late in results) / len(results)


def calibration(results):
    print(f"  {'chance given':14}{'flights':>8}{'average given':>15}{'actually late':>15}")
    edges = (0, 0.1, 0.2, 0.35, 0.5, 0.7, 1.01)
    for low, high in zip(edges, edges[1:]):
        group = [(p, late) for _, p, late in results if low <= p < high]
        if group:
            print(f"  {f'{low:.0%} to {min(high, 1):.0%}':14}{len(group):8}"
                  f"{sum(p for p, _ in group) / len(group):15.0%}{sum(a for _, a in group) / len(group):15.0%}")


def gain_range(before, after):
    """95% range for the drop in Brier score, resampling whole days."""
    days = defaultdict(lambda: [0, 0])
    for (day, p0, late), (_, p1, _) in zip(before, after):
        days[day][0] += (p0 - late) ** 2 - (p1 - late) ** 2
        days[day][1] += 1
    chooser, values = random.Random(0), list(days.values())
    samples = []
    for _ in range(2000):
        picked = chooser.choices(values, k=len(values))
        samples.append(sum(g for g, _ in picked) / sum(n for _, n in picked))
    samples.sort()
    return samples[50], samples[1949]


def matched_departures(rows):
    """Visiting airlines' departures, each with how its incoming flight went."""
    passengers = defaultdict(list)
    for r in rows:
        if not r["is_cargo"] and r["flight_no"].split()[0] not in BASED_HERE:
            passengers[r["flight_no"].split()[0]].append(r)
    matched = []
    for group in passengers.values():
        for arrival, departure in pair(group):
            if arrival["delay_minutes"] is not None and departure["delay_minutes"] is not None:
                matched.append({**departure, "left": time_left(arrival, departure),
                                "incoming_delay": arrival["delay_minutes"]})
    return sorted(matched, key=lambda r: r["at"])


def main():
    everything = [r for r in flights() if r["delay_minutes"] is not None]
    cut = sorted({r["service_date"] for r in everything})[-TEST_DAYS]

    print("THE FLIGHT'S RECORD, on days from", cut)
    for direction in ("departure", "arrival"):
        for cargo in (False, True):
            rows = [r for r in everything if r["direction"] == direction and r["is_cargo"] == cargo]
            results = [(day, from_record(record, r), r["delay_minutes"] >= LATE)
                       for day, today, record in walk(rows) if day >= cut for r in today]
            late = sum(a for *_, a in results) / len(results)
            guess_all = [(d, late, a) for d, _, a in results]
            print(f"\n{'cargo' if cargo else 'passenger'} {direction}s: Brier {brier(results):.4f}, "
                  f"same chance for everyone {brier(guess_all):.4f}")
            calibration(results)

    matched = matched_departures(flights())

    methods = defaultdict(list)
    for day, today, record in walk(matched):
        for r in today:
            late = r["delay_minutes"] >= LATE
            base = from_record(record, r)
            which, was_late = band(r["left"]), r["incoming_delay"] >= LATE
            typical = record.rate(("band", which), base)
            bands = range(len(EDGES) + 1)
            # The same sum the site does, so that what is tested is what is shown.
            own = band_chances([record.get(("flight band", r["flight_no"], b)) for b in bands], base,
                               [record.get(("band", b)) for b in bands])
            after = record.rate(("after", was_late), base)
            for name, p in (("record only", base),
                            ("time left, all flights", typical),
                            ("time left, this flight", own[which]),
                            ("incoming late or not", record.rate(("flight after", r["flight_no"], was_late), after))):
                methods[name].append((day, p, late))

    print(f"\nDEPARTURES WITH AN INCOMING FLIGHT\nPicking a method on days before {cut}:")
    early = {name: [x for x in results if x[0] < cut] for name, results in methods.items()}
    for name, results in early.items():
        print(f"  {name:26}Brier {brier(results):.4f}  ({len(results)} flights)")
    best = min(early, key=lambda name: brier(early[name]))

    base = [x for x in methods["record only"] if x[0] >= cut]
    chosen = [x for x in methods[best] if x[0] >= cut]
    low, high = gain_range(base, chosen)
    print(f"\nPicked: {best}. On the unseen days from {cut} ({len(chosen)} flights):")
    print(f"  record only {brier(base):.4f}, picked {brier(chosen):.4f}; "
          f"improvement {low:+.4f} to {high:+.4f} (must be above 0)")
    calibration(chosen)


if __name__ == "__main__":
    main()
