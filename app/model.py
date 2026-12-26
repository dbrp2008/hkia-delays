"""Does a model predict 30+ minute delays better than a flight's past record?

Passenger departures only. Run:  python -m app.model
Needs the saved flight files and data/weather/VHHH.csv.

The last TEST_DAYS days are hidden from training, and every "past record"
uses only flights from at least 2 days earlier, as the real site would.
The weather used is what actually happened, not a forecast, so real
predictions would do no better than this and probably worse.
"""
import bisect
import csv
import math
import random
from collections import defaultdict
from datetime import datetime, timedelta

from app.load import COLUMNS, read_files
from app.weather import OUT as WEATHER

WARM_UP_DAYS = 30       # only used to build up each flight's record
TEST_DAYS = 21          # never shown to the model while it learns
LAG = timedelta(days=2) # the newest data the site would have
PRIOR = 10              # how strongly a short record leans on the airline's rate


def read_weather():
    """Sorted report times, and (wind, gust, visibility, thunder, rain) for each."""
    times, values = [], []
    with WEATHER.open(encoding="utf-8") as file:
        for row in csv.DictReader(file):
            wind = float(row["sknt"] or 0)
            codes = row["wxcodes"]
            times.append(datetime.strptime(row["valid"], "%Y-%m-%d %H:%M"))
            values.append((wind, float(row["gust"] or wind), float(row["vsby"] or 6),
                           float("TS" in codes), float("RA" in codes)))
    return times, values


def departures():
    columns = COLUMNS.split(", ")
    rows = [dict(zip(columns, values)) for values, _ in read_files().values()]
    return sorted((r for r in rows if r["direction"] == "departure" and not r["is_cargo"]
                   and r["delay_minutes"] is not None),
                  key=lambda r: (r["service_date"], r["scheduled_time"]))


def examples():
    """One (date, past-record chance, features, weather, was it late) per flight."""
    rows = departures()
    by_day = defaultdict(list)
    for r in rows:
        by_day[r["service_date"]].append(r)
    days = sorted(by_day)
    times, weather = read_weather()

    flights, airlines = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
    overall = [0, 0]                     # [late, total]
    added = 0                            # how many days are in the record so far
    out = []
    for number, day in enumerate(days):
        while days[added] <= day - LAG:
            for r in by_day[days[added]]:
                late = r["delay_minutes"] >= 30
                for count in (flights[r["flight_no"]], airlines[r["airline"]], overall):
                    count[0] += late
                    count[1] += 1
            added += 1
        if number < WARM_UP_DAYS:
            continue
        everyone = overall[0] / overall[1]
        for r in by_day[day]:
            a_late, a_total = airlines.get(r["airline"], (0, 0))
            airline_rate = (a_late + PRIOR * everyone) / (a_total + PRIOR)
            late, total = flights.get(r["flight_no"], (0, 0))
            chance = (late + PRIOR * airline_rate) / (total + PRIOR)

            when = datetime.combine(day, r["scheduled_time"])
            i = bisect.bisect_right(times, when) - 1     # last report before departure
            hour = 2 * math.pi * (when.hour + when.minute / 60) / 24
            base = [math.log(chance / (1 - chance)), math.log(airline_rate / (1 - airline_rate)),
                    math.sin(hour), math.cos(hour)] + [float(day.weekday() == d) for d in range(7)]
            out.append((day, chance, base, list(weather[max(i, 0)]), r["delay_minutes"] >= 30))
    return out


def chance_of(weights, row):
    z = sum(w * x for w, x in zip(weights, row))
    return 1 / (1 + math.exp(-max(-30, min(30, z))))


def solve(matrix, vector):
    """Solve matrix * x = vector by Gaussian elimination."""
    n = len(vector)
    rows = [matrix[i] + [vector[i]] for i in range(n)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda i: abs(rows[i][col]))
        rows[col], rows[pivot] = rows[pivot], rows[col]
        for i in range(col + 1, n):
            factor = rows[i][col] / rows[col][col]
            for j in range(col, n + 1):
                rows[i][j] -= factor * rows[col][j]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (rows[i][n] - sum(rows[i][j] * x[j] for j in range(i + 1, n))) / rows[i][i]
    return x


def logistic_regression(train_x, train_y, test_x, penalty=1.0, steps=8):
    """Fit on the training flights and return a chance for each test flight.

    Written out here because Windows blocks scikit-learn on this computer.
    It uses Newton's method, with a small penalty that keeps weights modest.
    """
    # Put every feature on the same scale, using the training flights only.
    columns = list(zip(*train_x))
    means = [sum(c) / len(c) for c in columns]
    spreads = [math.sqrt(sum((v - m) ** 2 for v in c) / len(c)) or 1 for c, m in zip(columns, means)]
    scale = lambda rows: [[1.0] + [(v - m) / s for v, m, s in zip(r, means, spreads)] for r in rows]
    train, test = scale(train_x), scale(test_x)

    n = len(train[0])
    weights = [0.0] * n
    for _ in range(steps):
        gradient = [penalty * w for w in weights]
        hessian = [[penalty * (i == j) for j in range(n)] for i in range(n)]
        for row, answer in zip(train, train_y):
            p = chance_of(weights, row)
            error, spread = p - answer, p * (1 - p)
            for i in range(n):
                gradient[i] += error * row[i]
                part = spread * row[i]
                line = hessian[i]
                for j in range(i, n):
                    line[j] += part * row[j]
        for i in range(n):
            for j in range(i):
                hessian[i][j] = hessian[j][i]
        weights = [w - change for w, change in zip(weights, solve(hessian, gradient))]
    return [chance_of(weights, row) for row in test]


def brier(answers, p):
    return sum((a - b) ** 2 for a, b in zip(answers, p)) / len(p)


def log_loss(answers, p):
    return -sum(math.log(b if a else 1 - b) for a, b in zip(answers, p)) / len(p)


def auc(answers, p):
    """Chance that a late flight was scored above an on-time one (0.5 is a coin toss)."""
    order = sorted(range(len(p)), key=p.__getitem__)
    ranks, i = [0.0] * len(p), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and p[order[j + 1]] == p[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    late = sum(answers)
    total = sum(r for r, a in zip(ranks, answers) if a)
    return (total - late * (late + 1) / 2) / (late * (len(p) - late))


def main():
    data = examples()
    cut = sorted({d for d, *_ in data})[-TEST_DAYS]
    train = [e for e in data if e[0] < cut - LAG + timedelta(days=1)]
    test = [e for e in data if e[0] >= cut]
    answers = [e[4] for e in test]
    print(f"train {len(train)} flights, test {len(test)} flights from {cut}; "
          f"{sum(answers) / len(answers):.1%} of test flights were 30+ late")

    predictions = {"past record only": [e[1] for e in test]}
    for name, with_weather in (("model, no weather", False), ("model + weather", True)):
        features = lambda e: e[2] + (e[3] if with_weather else [])
        predictions[name] = logistic_regression(
            [features(e) for e in train], [e[4] for e in train], [features(e) for e in test])

    print(f"{'':26}{'Brier':>8}{'log loss':>10}{'AUC':>7}   (lower, lower, higher is better)")
    for name, p in predictions.items():
        print(f"{name:26}{brier(answers, p):8.4f}{log_loss(answers, p):10.4f}{auc(answers, p):7.3f}")

    # Is the gain real? Resample whole days, since one bad day delays many flights.
    by_day = defaultdict(list)
    for index, e in enumerate(test):
        by_day[e[0]].append(index)
    chooser = random.Random(0)
    base = predictions["past record only"]
    print("\nImprovement in Brier score over past record (95% range; must be above 0):")
    for name, p in list(predictions.items())[1:]:
        gains = {d: (sum((base[i] - answers[i]) ** 2 - (p[i] - answers[i]) ** 2 for i in ids), len(ids))
                 for d, ids in by_day.items()}
        samples = []
        for _ in range(2000):
            picked = chooser.choices(list(gains.values()), k=len(gains))
            samples.append(sum(g for g, _ in picked) / sum(n for _, n in picked))
        samples.sort()
        print(f"  {name:26}{samples[50]:+.4f} to {samples[1949]:+.4f}")


if __name__ == "__main__":
    main()
