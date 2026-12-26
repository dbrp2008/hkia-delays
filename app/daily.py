"""Add the days the database is missing, and refresh the most recent ones.

Run from the project folder:  python -m app.daily
It asks the database what it has, so it works on a machine with no saved files,
and catches up by itself after a skipped or failed run.

Yesterday is saved even though some flights haven't finished. The last few days
are fetched again on each run, which fills in the late ones.
"""
import os
import time
from datetime import datetime, timedelta
from http.client import HTTPException

from app.load import FEEDS as GROUPS      # folder name: (direction, is_cargo)
from app.load import connect, flight_row, save
from collect import DAYS_BACK, FEEDS, HKT, PAUSE_SECONDS, fetch, has_day


REFRESH_DAYS = 3        # yesterday and the two days before are fetched every time


def days_to_fetch(today, loaded):
    """List (day, feed) pairs to download, oldest first.

    loaded: a set of (day, direction, is_cargo) already in the database
    """
    wanted = []
    for back in range(DAYS_BACK, 0, -1):     # down to yesterday, never today
        day = today - timedelta(days=back)
        for feed, group in GROUPS.items():
            if back <= REFRESH_DAYS or (day, *group) not in loaded:
                wanted.append((day, feed))
    return wanted


def rows_for(day, feed, data):
    """Turn one reply from the airport into the shape that save() expects."""
    direction, is_cargo = GROUPS[feed]
    flights = {}
    for block in data:
        for flight in block["list"]:
            values, numbers = flight_row(direction, is_cargo, block["date"], flight)
            flights[values[:5]] = (values, numbers)
    return flights


def loaded_days(url):
    connection = connect(url)
    try:
        exists = connection.run("SELECT to_regclass('flights') IS NOT NULL")[0][0]
        if not exists:
            return set()
        rows = connection.run("SELECT DISTINCT service_date, direction, is_cargo FROM flights")
        return {tuple(row) for row in rows}
    finally:
        connection.close()


def store(url, flights):
    """Save one day in its own transaction, so earlier days stay if a later one fails."""
    connection = connect(url)
    try:
        connection.run("BEGIN")
        save(connection, flights)
        connection.run("COMMIT")
    finally:
        connection.close()


def main():
    from dotenv import load_dotenv

    load_dotenv()
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        raise SystemExit("DATABASE_URL is not set.")

    wanted = days_to_fetch(datetime.now(HKT).date(), loaded_days(url))
    print(f"{len(wanted)} day feeds to fetch")

    failed = 0
    for day, feed in wanted:
        try:
            data = fetch(day.isoformat(), *FEEDS[feed])
            if not has_day(data, day.isoformat()):
                raise ValueError(f"no flights in reply: {str(data)[:120]}")
            store(url, rows_for(day, feed, data))
            print("saved", day, feed)
        except (OSError, HTTPException, ValueError) as error:
            failed += 1
            print("FAILED", day, feed, error)
        time.sleep(PAUSE_SECONDS)

    if failed:
        # A non-zero exit marks the run as failed, so GitHub can tell you.
        raise SystemExit(f"{failed} failed")


if __name__ == "__main__":
    main()
