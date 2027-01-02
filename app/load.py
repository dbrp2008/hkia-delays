"""Load the saved flight files into the database.

Run from the project folder:  python -m app.load
Safe to run again: existing flights are updated, not duplicated.
"""
import json
import os
import ssl
from datetime import datetime, timedelta
from functools import cache
from pathlib import Path
from urllib.parse import unquote, urlsplit

from app.delay import delay_minutes
from app.flight_number import normalise

RAW = Path("data/raw")
SCHEMA = Path(__file__).with_name("schema.sql")
FEEDS = {                # folder name: (direction, is_cargo)
    "passenger-departures": ("departure", False),
    "passenger-arrivals": ("arrival", False),
    "cargo-departures": ("departure", True),
    "cargo-arrivals": ("arrival", True),
}
KEY = "direction, is_cargo, service_date, flight_no, scheduled_time"
COLUMNS = (KEY + ", airline, places, terminal, gate, stand, status_raw, "
           "actual_at, delay_minutes, cancelled")


def flight_row(direction, is_cargo, block_date, flight):
    """Turn one flight from a file into (values for COLUMNS, numbers)."""
    first = flight["flight"][0]
    status = flight.get("status") or ""
    delay = delay_minutes(block_date, flight["time"], status)
    scheduled = datetime.strptime(f"{block_date} {flight['time']}", "%Y-%m-%d %H:%M")
    actual = None if delay is None else scheduled + timedelta(minutes=delay)
    places = flight.get("destination") or flight.get("origin") or []

    values = (
        direction, is_cargo, scheduled.date(), first["no"], scheduled.time(),
        first["airline"], places,
        flight.get("terminal") or None,   # blank text is stored as "no value"
        flight.get("gate") or None,
        flight.get("stand") or None,
        status, actual, delay, status == "Cancelled",
    )
    numbers = {normalise(f["no"]) for f in flight["flight"]} - {None}
    return values, numbers


def read_files():
    """Read every saved file. One entry per flight, keyed so repeats collapse."""
    flights = {}
    for folder, (direction, is_cargo) in FEEDS.items():
        for path in sorted((RAW / folder).glob("*.json")):
            for block in json.loads(path.read_text(encoding="utf-8")):
                for flight in block["list"]:
                    values, numbers = flight_row(direction, is_cargo, block["date"], flight)
                    flights[values[:5]] = (values, numbers)
    return flights


# The type of each column, so the database can read the rows we send as JSON.
TYPES = ("direction text, is_cargo boolean, service_date date, flight_no text, "
         "scheduled_time time, airline text, places text[], terminal text, "
         "gate text, stand text, status_raw text, actual_at timestamp, "
         "delay_minutes integer, cancelled boolean, numbers text[]")
BATCH = 5000


def save(connection, flights):
    """Send the flights in batches of JSON, which is far faster than one by one."""
    records = [dict(zip(COLUMNS.split(", "), values), numbers=sorted(numbers))
               for values, numbers in flights.values()]
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in COLUMNS.split(", ")[5:])
    add_flights = (
        f"INSERT INTO flights ({COLUMNS}) "
        f"SELECT {COLUMNS} FROM jsonb_to_recordset(:rows::jsonb) AS t({TYPES}) "
        f"ON CONFLICT ({KEY}) DO UPDATE SET {updates}")
    add_numbers = (
        f"INSERT INTO flight_numbers (flight_id, number_normalised) "
        f"SELECT f.id, unnest(t.numbers) "
        f"FROM jsonb_to_recordset(:rows::jsonb) AS t({TYPES}) "
        f"JOIN flights f USING ({KEY}) "
        f"ON CONFLICT DO NOTHING")

    connection.run(SCHEMA.read_text(encoding="utf-8"))
    for start in range(0, len(records), BATCH):
        rows = json.dumps(records[start:start + BATCH], default=str)
        connection.run(add_flights, rows=rows)
        connection.run(add_numbers, rows=rows)
        print(f"sent {min(start + BATCH, len(records))} of {len(records)}")


@cache
def encryption_settings():
    """The settings for an encrypted connection, made once and then shared.

    Making them reads the computer's list of trusted certificates. That is slow
    on a small server, and the app opens a new connection for each request.
    """
    return ssl.create_default_context()


def connect(url, timeout=None):
    """Open an encrypted connection from a postgresql://... address.

    timeout: seconds to wait for a reply before giving up, or None to wait.
    """
    import pg8000.native   # written in pure Python, so there is no DLL to load

    parts = urlsplit(url)
    return pg8000.native.Connection(
        user=unquote(parts.username), password=unquote(parts.password),
        host=parts.hostname, port=parts.port or 5432,
        database=parts.path.lstrip("/"),
        ssl_context=encryption_settings(), timeout=timeout)


def main():
    # Imported here so the tests can run without the installed packages.
    from dotenv import load_dotenv

    load_dotenv()
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise SystemExit("DATABASE_URL is not set. Add it to the .env file.")
    flights = read_files()
    if not flights:
        raise SystemExit("No files found. Run collect.py first.")
    print(f"read {len(flights)} flights")

    connection = connect(url)
    try:
        # One transaction: if anything fails, nothing is saved.
        connection.run("BEGIN")
        save(connection, flights)
        connection.run("COMMIT")
        total = connection.run("SELECT count(*) FROM flights")[0][0]
    finally:
        connection.close()
    print(f"done: {total} flights in the database")


if __name__ == "__main__":
    main()
