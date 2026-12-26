"""Where a plane is right now, from volunteers' radio receivers.

adsb.lol is asked first (its data is under the ODbL licence), then adsb.fi if it
fails or can't see the plane. Nothing is saved to the database. The receivers are
on land, so a plane over an ocean is often invisible: the last place it was seen
is remembered for that.
"""
import json
import logging
import math
import os
import threading
import time
from datetime import datetime, timedelta
from urllib.parse import quote
from urllib.request import Request, urlopen

log = logging.getLogger(__name__)      # shows up in Render's Logs tab

HKG = (22.309, 113.915)
SOURCES = (
    ("adsb.lol", "https://api.adsb.lol/v2/callsign/"),
    ("adsb.fi", "https://opendata.adsb.fi/api/v2/callsign/"),
)
KEEP_SEEN = 30              # seconds an answer is shared between visitors
KEEP_UNSEEN = 60
REST_AFTER_FAILURE = 60     # adsb.fi may block an address that keeps failing
# A source that says how long to wait is rested for that long instead.
GAP = 1.1                   # adsb.fi allows one request a second
FORGET_AFTER = 16 * 3600    # about the longest flight into Hong Kong
KMH_PER_KNOT = 1.852


def adsb_lol_key():
    return os.environ.get("ADSB_LOL_KEY", "").strip()


def download(url):
    request = Request(url, headers={"User-Agent": "hkia-delays/1.0"})
    # Optional. Without one, adsb.lol's daily limit is shared by everyone on the same address.
    key = adsb_lol_key()
    if key and url.startswith("https://api.adsb.lol/"):
        request.add_header("x-api-key", key)
    with urlopen(request, timeout=8) as reply:
        return json.load(reply)


def distance_km(a, b):
    """Along the earth's surface, between two (latitude, longitude) points."""
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    half = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(half))


def airborne(entry, direction, km, now):
    """Should this flight be shown as flying? Returns (departed, since when) or None.

    Departures are only followed until the airport marks them as gone: where they
    go next isn't what this site is about. departed is False for one it hasn't
    marked, which is only shown if the plane is actually seen flying.
    """
    scheduled = datetime.fromisoformat(f"{entry['date']}T{entry['scheduled']}").replace(tzinfo=now.tzinfo)
    flight = timedelta(hours=km / 750 + 0.5)        # a rough flying time
    hour = timedelta(hours=1)
    changed = scheduled + timedelta(minutes=entry["minutes"] or 0)
    if direction == "arrival":
        since = changed - flight - hour / 2
        if entry["state"] in ("expected", "waiting", "other") and since <= now <= changed + hour:
            return True, since
    elif entry["state"] in ("waiting", "other") and hour / 2 <= now - scheduled <= flight:
        return False, scheduled
    return None


def along(sighting, start, end):
    """How far between the two airports, or None if it is nowhere near the route."""
    here = (sighting["lat"], sighting["lon"])
    flown, left = distance_km(start, here), distance_km(here, end)
    if flown + left > 1.5 * distance_km(start, end) + 300:
        return None     # another flight using the same callsign
    return {**sighting, "progress": flown / (flown + left), "km_left": round(left)}


class PositionFeed:
    """Asks the two sources, shares answers and remembers the last sighting."""

    def __init__(self, fetcher=download, clock=time.monotonic, sleep=time.sleep):
        self.fetcher = fetcher
        self.clock = clock
        self.sleep = sleep
        self.answers = {}       # callsign: (expires, did any source reply)
        self.seen = {}          # callsign: last sighting
        self.asked = {}         # source: when last asked
        self.resting = {}       # source: not to be asked before this
        self.lock = threading.Lock()

    def get(self, callsign):
        """The last sighting with its age, or None if it hasn't been seen.

        Raises OSError if neither source can be read and nothing is remembered.
        """
        with self.lock:
            entry = self.answers.get(callsign)
            if entry is None or self.clock() >= entry[0]:
                sighting, replied = self._ask(callsign)
                if sighting:
                    self.seen[callsign] = sighting
                keep = KEEP_SEEN if sighting else KEEP_UNSEEN
                entry = self.answers[callsign] = (self.clock() + keep, replied)
            now = self.clock()
            self.seen = {k: v for k, v in self.seen.items() if now - v["at"] < FORGET_AFTER}
            sighting = self.seen.get(callsign)
        if sighting is None:
            if not entry[1]:
                raise OSError("no position source could be read")
            return None
        result = {k: v for k, v in sighting.items() if k != "at"}
        result["age_seconds"] = round(now - sighting["at"])
        return result

    def _ask(self, callsign):
        replied = False
        why_not = []        # why an earlier source wasn't the one that answered
        for name, url in SOURCES:
            if self.clock() < self.resting.get(name, 0):
                why_not.append(f"{name} is resting after a failure")
                continue
            wait = self.asked.get(name, -GAP) + GAP - self.clock()
            if wait > 0:
                self.sleep(wait)
            self.asked[name] = self.clock()
            try:
                planes = self.fetcher(url + quote(callsign))["ac"] or []
            except (OSError, ValueError, KeyError, TypeError) as error:
                # A "too many requests" reply may say how long to wait.
                headers = getattr(error, "headers", None)   # only web errors have them
                wait_asked = headers.get("Retry-After") if headers else None
                log.warning("position: %s failed for %s: %s%s (adsb.lol key %s)", name, callsign, error,
                            f" (retry after {wait_asked} s)" if wait_asked else "",
                            "set" if adsb_lol_key() else "not set")
                why_not.append(f"{name} failed")
                asked_for = str(wait_asked or "")
                rest = int(asked_for) if asked_for.isdigit() else REST_AFTER_FAILURE
                self.resting[name] = self.clock() + rest
                continue
            replied = True
            for plane in planes:
                if plane.get("lat") is None or plane.get("lon") is None:
                    continue
                if why_not:     # so the log says why the first choice wasn't used
                    log.warning("position: %s came from %s because %s (adsb.lol key %s)", callsign, name,
                                "; ".join(why_not), "set" if adsb_lol_key() else "not set")
                height, speed = plane.get("alt_baro"), plane.get("gs")
                return {
                    "lat": plane["lat"],
                    "lon": plane["lon"],
                    "on_ground": height == "ground",
                    "altitude_ft": None if height == "ground" else height,
                    "speed_kmh": None if speed is None else round(speed * KMH_PER_KNOT),
                    "source": name,
                    "at": self.clock() - plane.get("seen_pos", 0),
                }, True
            why_not.append(f"{name} replied without this plane")
        return None, replied


def track(entries, direction, now, coords, positions):
    """What the plane bar shows for a flight's entries in today's live feed."""
    for entry in entries:
        if not entry["callsign"] or not entry["places"]:
            continue
        # places are in the order flown: take the stop next to Hong Kong.
        far = entry["places"][-1 if direction == "arrival" else 0]
        if far not in coords:
            continue
        ends = (far, "HKG") if direction == "arrival" else ("HKG", far)
        start, end = (coords[far], HKG) if direction == "arrival" else (HKG, coords[far])
        state = airborne(entry, direction, distance_km(start, end), now)
        if state is None:
            continue
        departed, since = state
        sighting = positions.get(entry["callsign"])
        if sighting and sighting["age_seconds"] > (now - since).total_seconds():
            sighting = None     # seen before this flight could have left
        place = sighting and along(sighting, start, end)
        if not departed and (place is None or place["on_ground"]):
            continue
        return {"flying": True, "departed": departed, "from": ends[0], "to": ends[1], "position": place}
    return {"flying": False}
