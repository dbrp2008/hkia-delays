"""Today's status for one flight, read from the airport's feed.

This is kept apart from the past stats: nothing here is saved to the database,
and it can be switched off (see LIVE_STATUS in .env).
"""
import json
import threading
import time
from datetime import datetime, timedelta
from urllib.request import Request, urlopen

from app.delay import delay_minutes
from app.flight_number import normalise, plain
from collect import FEEDS, HKT, URL

KEEP_SECONDS = 60       # reuse one reply for a minute
NEW_COPY_SECONDS = 300  # how often to make the airport's network fetch a new copy
RETRY_SECONDS = 60      # after a failure, wait before asking again

FEED_NAMES = {          # (direction, is_cargo): feed
    ("departure", False): "passenger-departures",
    ("arrival", False): "passenger-arrivals",
    ("departure", True): "cargo-departures",
    ("arrival", True): "cargo-arrivals",
}


def fetch_fresh(day, cargo, arrival):
    """Today's feed, and how old the copy we were given is, in seconds.

    The airport's content network goes on serving a saved copy for hours. The
    value at the end of the address changes every 5 minutes, so the network has
    to ask the airport again, but no more often than that.
    """
    url = URL.format(day, cargo, arrival) + f"&t={int(time.time() // NEW_COPY_SECONDS)}"
    request = Request(url, headers={"User-Agent": "hkia-delays/1.0"})
    with urlopen(request, timeout=30) as response:
        return json.load(response), int(response.headers.get("Age") or 0)


class LiveFeed:
    """Fetches today's feed, and shares each reply between visitors."""

    def __init__(self, fetcher=fetch_fresh, clock=time.monotonic):
        self.fetcher = fetcher
        self.clock = clock
        self.saved = {}                 # (day, feed): (expires, checked, data or None, as_of)
        # One lock per feed, so two visitors don't both ask the airport for the same
        # one, while different feeds can be fetched at the same time.
        self.locks = {name: threading.Lock() for name in FEEDS}
        self.tidying = threading.Lock()     # for changing self.saved

    def get(self, day, feed):
        """Return (data, time checked, time the data is from).

        Raises OSError if the airport can't be read.
        """
        with self.locks[feed]:
            entry = self.saved.get((day, feed))
            if entry is None or self.clock() >= entry[0]:
                now = datetime.now(HKT)
                age = 0
                try:
                    data, age = self.fetcher(day, *FEEDS[feed])
                    if not isinstance(data, list):
                        data = None
                except (OSError, ValueError):
                    data = None
                keep = KEEP_SECONDS if data is not None else RETRY_SECONDS
                entry = (self.clock() + keep, now.strftime("%H:%M"), data,
                         (now - timedelta(seconds=age)).strftime("%H:%M"))
                with self.tidying:
                    self.saved = {k: v for k, v in self.saved.items() if k[0] == day}
                    self.saved[(day, feed)] = entry
        if entry[2] is None:
            raise OSError("the airport feed could not be read")
        return entry[2], entry[1], entry[3]


def describe(block_date, scheduled, status):
    """Say what a status means: its state, the time in it, and minutes late."""
    status = status or ""
    first_time = next((word for word in status.split() if ":" in word), None)
    if status.startswith(("Dep ", "At gate ")):
        state = "departed" if status.startswith("Dep ") else "arrived"
        minutes = delay_minutes(block_date, scheduled, status)
    elif status.startswith("Est at "):
        state = "expected"
        minutes = delay_minutes(block_date, scheduled, status.replace("Est at", "Dep"))
    elif status.startswith("Landed "):
        state, minutes = "landed", None     # delay is measured at the gate
    elif status == "Cancelled":
        state, minutes = "cancelled", None
    elif not status:
        state, minutes = "waiting", None
    else:
        state, minutes = "other", None      # Boarding, Final Call and so on
    # For the delay chance: how late the plane is arriving, as far as is known.
    # A landing time is a little before the gate time, but it is close.
    arriving = minutes
    if state == "landed":
        arriving = delay_minutes(block_date, scheduled, status.replace("Landed", "Dep"))
    return {"state": state, "time": first_time, "minutes": minutes, "status": status,
            "arrival_minutes": arriving}


def find(data, number):
    """Every entry in a reply that was sold under this flight number."""
    found = []
    for block in data:
        for flight in block["list"]:
            if any(normalise(f["no"]) == number for f in flight["flight"]):
                # What the plane itself transmits: airline code and number, "CPA883".
                operator = flight["flight"][0]
                code = operator.get("airline")
                found.append({"date": block["date"], "scheduled": flight["time"],
                              "callsign": code + plain(operator["no"]).split()[-1].lstrip("0") if code else "",
                              "places": flight.get("origin") or flight.get("destination") or [],
                              # Who flies it, which may not be the number asked for.
                              "flight_no": plain(operator["no"]), "airline": code,
                              **describe(block["date"], flight["time"], flight.get("status"))})
    return sorted(found, key=lambda f: (f["date"], f["scheduled"]))
