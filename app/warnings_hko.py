"""Weather warnings currently in force, from the Hong Kong Observatory."""
import json
import threading
import time
from urllib.request import Request, urlopen

URL = "https://data.weather.gov.hk/weatherAPI/opendata/weather.php?dataType=warnsum&lang=en"
KEEP_SECONDS = 300      # reuse one reply for 5 minutes
RETRY_SECONDS = 60      # after a failure, wait before asking again

# The warnings that can disrupt flights: typhoon, rainstorm, thunderstorm.
WANTED = ("WTCSGNL", "WRAIN", "WTS")


def fetch():
    request = Request(URL, headers={"User-Agent": "hkia-delays/1.0"})
    with urlopen(request, timeout=10) as response:
        return json.load(response)


def level(code):
    """How serious: 3 is No. 8 or above, or red/black rain. 2 is No. 3."""
    if code.startswith(("TC8", "TC9", "TC10")) or code in ("WRAINR", "WRAINB"):
        return 3
    return 2 if code == "TC3" else 1


def in_force(data):
    """Turn HKO's reply into a list of warnings. {} means none are out."""
    found = []
    for key in WANTED:
        warning = data.get(key)
        # A cancelled warning can still be listed for a while.
        if not warning or "CANCEL" in (warning.get("actionCode"), warning.get("code")):
            continue
        name = warning["name"]
        if key == "WTCSGNL":
            name = warning.get("type") or name          # "Strong Wind Signal No. 3"
        elif key == "WRAIN" and warning.get("type"):
            name = f"{warning['type']} Rainstorm Warning Signal"
        found.append({"name": name, "level": level(warning.get("code", ""))})
    return found

class Warnings:
    """Fetches the warnings, and shares each reply between visitors."""

    def __init__(self, fetcher=fetch, clock=time.monotonic):
        self.fetcher = fetcher
        self.clock = clock
        self.expires = 0
        self.found = None               # None means HKO could not be read
        self.lock = threading.Lock()

    def current(self):
        with self.lock:
            if self.clock() >= self.expires:
                try:
                    self.found = in_force(self.fetcher())
                except (OSError, ValueError, KeyError, AttributeError):
                    self.found = None
                self.expires = self.clock() + (RETRY_SECONDS if self.found is None else KEEP_SECONDS)
            return self.found
