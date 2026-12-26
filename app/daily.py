"""Add any finished days that the database is still missing.

Run from the project folder:  python -m app.daily
It asks the database what it has, so it works on a machine with no saved files,
and catches up by itself after a skipped or failed run.
"""
import os
import time
from datetime import datetime, timedelta
from http.client import HTTPException

from app.load import FEEDS as GROUPS      # folder name: (direction, is_cargo)
from app.load import connect, flight_row, save
from collect import DAYS_BACK, FEEDS, HKT, PAUSE_SECONDS, fetch, has_day


def missing_days(today, loaded):
    """List (day, feed) pairs not yet loaded, oldest first.

    loaded: a set of (day, direction, is_cargo) already in the database
    """
    missing = []
    # Stops 2 days ago, so flights that finished after midnight have their final time.
    for back in range(DAYS_BACK, 1, -1):
        day = today - timedelta(days=back)
        for feed, group in GROUPS.items():
            if (day, *group) not in loaded:
                missing.append((day, feed))
    return missing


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

    missing = missing_days(datetime.now(HKT).date(), loaded_days(url))
    print(f"{len(missing)} day feeds missing")

    failed = 0
    for day, feed in missing:
        try:
            data = fetch(day.isoformat(), *FEEDS[feed])
            if not has_day(data, day.isoformat()):
                raise ValueError(f"no flights in reply: {str(data)[:120]}")
            store(url, rows_for(day, feed, data))
            print("added", day, feed)
        except (OSError, HTTPException, ValueError) as error:
            failed += 1
            print("FAILED", day, feed, error)
        time.sleep(PAUSE_SECONDS)

    if failed:
        # A non-zero exit marks the run as failed, so GitHub can tell you.
        raise SystemExit(f"{failed} failed")


if __name__ == "__main__":
    main()
