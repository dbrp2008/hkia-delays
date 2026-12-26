"""Turn a list of flights into the numbers shown on the page."""
from statistics import median

FEW = 10          # under this many records, don't judge a flight on its own
RECENT = 14       # how many flights the bar chart shows
MIN_RANKED = 30   # records a flight needs before it is ranked
TOP = 10          # how many flights each ranking table shows


def summarise(rows):
    """rows: dicts with service_date, scheduled_time, delay_minutes, cancelled.

    Cancelled flights are counted separately, never as delays. Flights with no
    actual time (delay_minutes is None) are left out of the delay figures.
    """
    timed = sorted((r for r in rows if r["delay_minutes"] is not None),
                   key=lambda r: (r["service_date"], r["scheduled_time"]))
    delays = [r["delay_minutes"] for r in timed]
    return {
        "counted": len(delays),
        "cancelled": sum(1 for r in rows if r["cancelled"]),
        "late15": sum(1 for d in delays if d >= 15),
        "late30": sum(1 for d in delays if d >= 30),
        "median": round(median(delays)) if delays else None,
        "recent": [{"date": r["service_date"].isoformat(), "minutes": r["delay_minutes"]}
                   for r in timed[-RECENT:]],
    }


def rank(rows, sort):
    """Split flights into the most and least delayed.

    rows: dicts with flight_no, counted, late15, late30, average and place.
    sort: "share" (of flights 30+ minutes late) or "average" (delay in minutes).
    Ties are settled by the other measure, then by who has more records.
    The least delayed count 15+ minutes, because many flights are never 30+ late.
    """
    share = lambda r: r["late30"] / r["counted"]
    early_share = lambda r: r["late15"] / r["counted"]
    average = lambda r: r["average"]
    first, second = (share, average) if sort == "share" else (average, share)
    worst = sorted(rows, key=lambda r: (-first(r), -second(r), -r["counted"], r["flight_no"]))
    low, then = (early_share, average) if sort == "share" else (average, share)
    best = sorted(rows, key=lambda r: (low(r), then(r), -r["counted"], r["flight_no"]))
    return worst[:TOP], best[:TOP]
