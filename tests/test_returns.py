import unittest
from datetime import date, time, timedelta

from app.returns import candidates, compare, flown_out

COORDS = {"LAX": (33.94, -118.41), "TPE": (25.08, 121.23), "MEL": (-37.67, 144.84)}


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


class PairTest(unittest.TestCase):
    def find(self, number, *rows):
        found = flown_out(list(rows), number, COORDS)
        return found and (found["flight_no"], found["checked"], found["lag"])

    def test_checked_pair_two_days_apart(self):
        self.assertEqual(self.find("CX 883", out("CX 882", "LAX", 19), back("CX 883", "LAX", 5)),
                         ("CX 882", True, 2))

    def test_next_number_down_is_likely(self):
        self.assertEqual(self.find("CX 473", out("CX 472", "TPE", 15), back("CX 473", "TPE", 20)),
                         ("CX 472", False, 0))

    def test_next_number_up_when_nothing_below(self):
        self.assertEqual(self.find("CX 104", out("CX 105", "MEL", 0), back("CX 104", "MEL", 21)),
                         ("CX 105", False, 0))

    def test_a_number_spoken_for_is_not_reused(self):
        # CX 251's plane comes back as CX 252, so it can't also be CX 250's.
        self.assertIsNone(self.find("CX 250", out("CX 251", "LAX", 23), back("CX 250", "LAX", 14)))

    def test_another_city_is_not_a_pair(self):
        self.assertIsNone(self.find("CX 473", out("CX 472", "MEL", 15), back("CX 473", "TPE", 20)))

    def test_only_hong_kong_airlines(self):
        self.assertEqual(candidates("EK 383"), [])
        self.assertIn("CX 882", candidates("CX 883"))


if __name__ == "__main__":
    unittest.main()
