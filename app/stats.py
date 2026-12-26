"""Turn a list of flights into the numbers shown on the page."""
from statistics import median

FEW = 10          # under this many records, don't judge a flight on its own
RECENT = 14       # how many flights the bar chart shows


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
