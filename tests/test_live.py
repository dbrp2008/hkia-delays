import io
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from app.live import LiveFeed, describe, fetch_fresh, find

DATA = [{"date": "2026-12-27", "list": [
    {"time": "22:45", "status": "Est at 02:00 (28/12/2026)",
     "flight": [{"no": "UA 821", "airline": "UAL"}, {"no": "NH 7000", "airline": "ANA"}]}]}]


class DescribeTest(unittest.TestCase):
    def test_states(self):
        cases = [
            ("Dep 10:05", "departed", "10:05", 5),
            ("At gate 09:50", "arrived", "09:50", -10),
            ("Est at 11:00", "expected", "11:00", 60),
            ("Landed 10:20", "landed", "10:20", None),
            ("Boarding", "other", None, None),
            ("Cancelled", "cancelled", None, None),
            ("", "waiting", None, None),
        ]
        for status, state, when, minutes in cases:
            with self.subTest(status=status):
                got = describe("2026-12-27", "10:00", status)
                self.assertEqual((got["state"], got["time"], got["minutes"]), (state, when, minutes))


class FindTest(unittest.TestCase):
    def test_any_number_matches_and_midnight_works(self):
        for number in ("UA821", "NH7000"):
            with self.subTest(number=number):
                self.assertEqual(find(DATA, number)[0]["minutes"], 195)
                self.assertEqual(find(DATA, number)[0]["callsign"], "UAL821")     # the operator's
        self.assertEqual(find(DATA, "XX1"), [])


class CacheTest(unittest.TestCase):
    def test_one_request_is_shared_until_it_expires(self):
        calls, now = [], [0]
        feed = LiveFeed(fetcher=lambda *args: calls.append(args) or (DATA, 0), clock=lambda: now[0])
        feed.get("2026-12-27", "passenger-departures")
        feed.get("2026-12-27", "passenger-departures")
        self.assertEqual(len(calls), 1)
        now[0] = 301
        feed.get("2026-12-27", "passenger-departures")
        self.assertEqual(len(calls), 2)

    def test_failure_is_not_retried_at_once(self):
        calls = []

        def broken(*args):
            calls.append(args)
            raise OSError("down")

        feed = LiveFeed(fetcher=broken, clock=lambda: 0)
        for _ in range(3):
            with self.assertRaises(OSError):
                feed.get("2026-12-27", "passenger-departures")
        self.assertEqual(len(calls), 1)

    def test_two_feeds_are_fetched_at_the_same_time(self):
        both = threading.Barrier(2, timeout=5)  # breaks unless both fetches are inside

        def fetcher(*args):
            both.wait()
            return DATA, 0

        feed = LiveFeed(fetcher=fetcher, clock=lambda: 0)
        with ThreadPoolExecutor(max_workers=2) as pool:
            replies = [pool.submit(feed.get, "2026-12-27", name)
                       for name in ("passenger-departures", "cargo-departures")]
        self.assertEqual([reply.result()[0] for reply in replies], [DATA, DATA])


class FreshCopyTest(unittest.TestCase):
    def test_address_changes_every_5_minutes_and_age_is_read(self):
        asked = []

        def fake(request, timeout):
            asked.append(request.full_url)
            reply = io.BytesIO(b"[]")
            reply.headers = {"Age": "42"}
            return reply

        with patch("app.live.urlopen", fake):
            for seconds in (600, 899, 900):
                with patch("app.live.time.time", lambda: seconds):
                    self.assertEqual(fetch_fresh("2026-12-27", "false", "true"), ([], 42))
        self.assertEqual(asked[0], asked[1])
        self.assertNotEqual(asked[1], asked[2])

    def test_old_copy_is_dated_earlier_than_it_was_checked(self):
        feed = LiveFeed(fetcher=lambda *args: (DATA, 3600), clock=lambda: 0)
        _, checked, as_of = feed.get("2026-12-27", "passenger-departures")
        self.assertNotEqual(checked, as_of)


class ArrivalMinutesTest(unittest.TestCase):
    def test_landed_still_says_how_late(self):
        entry = describe("2026-12-27", "05:05", "Landed 05:52")
        self.assertIsNone(entry["minutes"])
        self.assertEqual(entry["arrival_minutes"], 47)


if __name__ == "__main__":
    unittest.main()
