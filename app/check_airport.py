"""Ask the airport for one recent day, to prove this machine is allowed to.

Run from the project folder:  python -m app.check_airport
"""
from datetime import datetime, timedelta

from collect import FEEDS, HKT, fetch, has_day


def main():
    day = (datetime.now(HKT).date() - timedelta(days=2)).isoformat()
    data = fetch(day, *FEEDS["passenger-departures"])
    if not has_day(data, day):
        raise SystemExit(f"Reply for {day} had no flights: {str(data)[:120]}")
    print(f"The airport accepted this machine and returned flights for {day}.")


if __name__ == "__main__":
    main()
