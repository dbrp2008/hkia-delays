import io
import os
import unittest
from datetime import datetime
from unittest.mock import patch
from urllib.error import HTTPError

from app.position import HKG, PositionFeed, airborne, along, download, track
from collect import HKT

LAX = (33.9425, -118.408)
TPE = (25.0777, 121.233)


def now(text):
    return datetime.fromisoformat(text).replace(tzinfo=HKT)


def entry(state, minutes=None, scheduled="12:00", places=("TPE",)):
    return {"date": "2026-12-27", "scheduled": scheduled, "state": state, "minutes": minutes,
            "callsign": "CPA1", "places": list(places)}


def plane(lat, lon, **more):
    return {"ac": [{"lat": lat, "lon": lon, "alt_baro": 30000, "gs": 400, "seen_pos": 5, **more}]}


class AirborneTest(unittest.TestCase):
    def test_departure(self):
        # Once it has left Hong Kong it is no longer followed.
        self.assertIsNone(airborne(entry("departed", 10), "departure", 800, now("2026-12-27T12:30")))
        self.assertFalse(airborne(entry("other"), "departure", 800, now("2026-12-27T12:45"))[0])

    def test_arrival(self):
        self.assertTrue(airborne(entry("expected", 30), "arrival", 800, now("2026-12-27T11:30")))
        self.assertIsNone(airborne(entry("waiting"), "arrival", 800, now("2026-12-27T06:00")))
        self.assertIsNone(airborne(entry("landed"), "arrival", 800, now("2026-12-27T11:55")))


class AlongTest(unittest.TestCase):
    def test_share_of_the_way_and_wrong_route(self):
        half = along({"lat": 23.7, "lon": 117.6}, TPE, HKG)
        self.assertAlmostEqual(half["progress"], 0.5, delta=0.1)
        self.assertIsNone(along({"lat": 51.5, "lon": 0}, TPE, HKG))


class FeedTest(unittest.TestCase):
    def feed(self, replies, clock):
        """replies: {"adsb.lol": reply or error, "adsb.fi": ...}"""
        def fetch(url):
            reply = replies["adsb.lol" if "adsb.lol" in url else "adsb.fi"]
            if isinstance(reply, Exception):
                raise reply
            return reply
        return PositionFeed(fetcher=fetch, clock=lambda: clock[0], sleep=lambda s: None)

    def test_second_source_covers_the_first(self):
        for first in (OSError("429"), {"ac": []}):
            with self.subTest(first=first):
                got = self.feed({"adsb.lol": first, "adsb.fi": plane(23, 118)}, [100]).get("CPA1")
                self.assertEqual((got["source"], got["age_seconds"], got["speed_kmh"]), ("adsb.fi", 5, 741))

    def test_rests_only_as_long_as_it_is_asked_to(self):
        busy = HTTPError("url", 429, "Too Many Requests", {"Retry-After": "2"}, None)
        replies, clock = {"adsb.lol": busy, "adsb.fi": plane(23, 118)}, [100]
        feed = self.feed(replies, clock)
        self.assertEqual(feed.get("CPA1")["source"], "adsb.fi")
        replies["adsb.lol"], clock[0] = plane(23, 118), 103
        self.assertEqual(feed.get("CPA2")["source"], "adsb.lol")

    def test_a_failure_is_logged_with_its_reason(self):
        with self.assertLogs("app.position", "WARNING") as logs:
            self.feed({"adsb.lol": OSError("HTTP Error 429"), "adsb.fi": plane(23, 118)}, [100]).get("CPA1")
        self.assertIn("adsb.lol failed for CPA1: HTTP Error 429", logs.output[0])
        self.assertIn("came from adsb.fi because adsb.lol failed", logs.output[1])

    def test_an_empty_reply_is_logged_when_the_fallback_answers(self):
        with self.assertLogs("app.position", "WARNING") as logs:
            self.feed({"adsb.lol": {"ac": []}, "adsb.fi": plane(23, 118)}, [100]).get("CPA1")
        self.assertIn("because adsb.lol replied without this plane", logs.output[0])

    def test_last_sighting_is_kept_with_its_age(self):
        replies, clock = {"adsb.lol": plane(23, 118), "adsb.fi": {"ac": []}}, [100]
        feed = self.feed(replies, clock)
        feed.get("CPA1")
        replies["adsb.lol"], clock[0] = {"ac": []}, 400
        self.assertEqual(feed.get("CPA1")["age_seconds"], 305)

    def test_both_sources_down(self):
        with self.assertRaises(OSError):
            self.feed({"adsb.lol": OSError(), "adsb.fi": OSError()}, [100]).get("CPA1")


class KeyTest(unittest.TestCase):
    def test_key_goes_to_adsb_lol_only(self):
        sent = {}

        def fake(request, timeout):
            sent[request.host] = request.get_header("X-api-key")
            return io.BytesIO(b"{}")

        with patch("app.position.urlopen", fake), patch.dict(os.environ, {"ADSB_LOL_KEY": "made-up"}):
            download("https://api.adsb.lol/v2/callsign/CPA1")
            download("https://opendata.adsb.fi/api/v2/callsign/CPA1")
        self.assertEqual(sent, {"api.adsb.lol": "made-up", "opendata.adsb.fi": None})


class TrackTest(unittest.TestCase):
    coords = {"TPE": TPE, "LAX": LAX}

    class Seen:
        def __init__(self, sighting):
            self.sighting = sighting

        def get(self, callsign):
            return self.sighting

    def test_unmarked_departure_needs_a_sighting(self):
        when = now("2026-12-27T13:00")
        unseen = track([entry("other")], "departure", when, self.coords, self.Seen(None))
        self.assertFalse(unseen["flying"])
        sighting = {"lat": 23.7, "lon": 117.6, "on_ground": False, "age_seconds": 5}
        seen = track([entry("other")], "departure", when, self.coords, self.Seen(sighting))
        self.assertEqual((seen["flying"], seen["departed"], seen["to"]), (True, False, "TPE"))

    def test_arrival_out_of_range_still_shows_the_route(self):
        got = track([entry("waiting", places=["LAX"])], "arrival", now("2026-12-27T08:00"),
                    self.coords, self.Seen(None))
        self.assertEqual((got["flying"], got["from"], got["position"]), (True, "LAX", None))


if __name__ == "__main__":
    unittest.main()
