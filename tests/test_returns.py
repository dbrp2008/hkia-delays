import unittest
from datetime import date, time, timedelta
from unittest.mock import patch

from app.returns import candidates, compare, flown_out

# Stands in for app/return_pairs.json, which is rebuilt from time to time.
KNOWN = {"days": ["2026-12-23", "2026-12-26"],
         "pairs": {"CX 883": "CX 882", "CX 256": "CX 239"},
         "once": {"CX 708": "CX 701"}, "varies": ["CX 365"]}

COORDS = {"LAX": (33.94, -118.41), "TPE": (25.08, 121.23), "MEL": (-37.67, 144.84),
          "LHR": (51.47, -0.45)}


def row(day, minutes, cancelled=False):
    return {"service_date": date(2026, 12, 1) + timedelta(days=day),
            "delay_minutes": minutes, "cancelled": cancelled}


def flight(number, direction, city, hour, day=0):
    return {**row(day, 0), "flight_no": number, "direction": direction,
            "places": [city], "scheduled_time": time(hour, 0)}


def out(number, city, hour):
    return flight(number, "departure", city, hour)


def back(number, city, hour):
    return flight(number, "arrival", city, hour)


class CompareTest(unittest.TestCase):
    def test_the_flight_out_is_matched_days_earlier(self):
        outs = [row(0, 120), row(1, 0), row(2, 59), row(3, None, cancelled=True)]
        backs = [row(2, 45), row(3, 40), row(4, 10), row(5, 90)]
        found = compare(backs, outs, lag=2)
        self.assertEqual(found["after_late"], {"late": 1, "total": 1})     # 120 min, then 45
        self.assertEqual(found["otherwise"], {"late": 1, "total": 2})      # the cancelled day is left out

    def test_only_the_latest_days_are_sent(self):
        found = compare([], [row(day, day) for day in range(10)], lag=1)
        self.assertEqual(list(found["recent"]), ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10"])
        self.assertEqual(found["recent"]["2026-12-10"], {"minutes": 9, "cancelled": False})


@patch("app.returns.KNOWN", KNOWN)
class PairTest(unittest.TestCase):
    def find(self, number, *rows):
        found = flown_out(list(rows), number, COORDS)
        return found and (found["flight_no"], found["checked"], found["lag"])

    def test_a_seen_pair_two_days_apart(self):
        self.assertEqual(self.find("CX 883", out("CX 882", "LAX", 19), back("CX 883", "LAX", 5)),
                         ("CX 882", True, 2))

    def test_next_number_down_is_likely(self):
        self.assertEqual(self.find("CX 473", out("CX 472", "TPE", 15), back("CX 473", "TPE", 20)),
                         ("CX 472", False, 0))

    def test_next_number_up_when_nothing_below(self):
        self.assertEqual(self.find("CX 104", out("CX 105", "MEL", 0), back("CX 104", "MEL", 21)),
                         ("CX 105", False, 0))

    def test_a_number_spoken_for_is_not_reused(self):
        # CX 882's plane comes back as CX 883, so it can't also be CX 881's.
        self.assertIsNone(self.find("CX 881", out("CX 882", "LAX", 19), back("CX 881", "LAX", 6)))

    def test_seen_once_is_only_likely(self):
        self.assertEqual(self.find("CX 708", out("CX 701", "TPE", 15), back("CX 708", "TPE", 20)),
                         ("CX 701", False, 0))

    def test_a_return_that_varies_is_left_alone(self):
        self.assertIsNone(self.find("CX 365", out("CX 364", "TPE", 15), back("CX 365", "TPE", 20)))

    def test_a_seen_pair_beats_the_rule(self):
        # CX 255 is next to CX 256, but its plane comes home as CX 250.
        rows = [out("CX 255", "LHR", 0), out("CX 239", "LHR", 10), back("CX 256", "LHR", 16)]
        self.assertEqual(self.find("CX 256", *rows), ("CX 239", True, 1))

    def test_another_city_is_not_a_pair(self):
        self.assertIsNone(self.find("CX 473", out("CX 472", "MEL", 15), back("CX 473", "TPE", 20)))

    def test_only_hong_kong_airlines(self):
        self.assertEqual(candidates("EK 383"), [])
        self.assertIn("CX 882", candidates("CX 883"))


if __name__ == "__main__":
    unittest.main()
