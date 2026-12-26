import unittest
from datetime import date

from app.daily import missing_days, rows_for

TODAY = date(2026, 12, 27)


class MissingDaysTest(unittest.TestCase):
    def test_empty_database_needs_every_day_and_feed(self):
        missing = missing_days(TODAY, set())
        self.assertEqual(len(missing), 90 * 4)
        self.assertEqual(missing[0][0], date(2026, 9, 27))     # oldest first
        self.assertEqual(missing[-1][0], date(2026, 12, 25))   # 2 days ago

    def test_only_the_gap_is_returned(self):
        loaded = {(day, direction, cargo)
                  for day, _ in missing_days(TODAY, set())
                  for direction in ("departure", "arrival")
                  for cargo in (False, True)}
        loaded.remove((date(2026, 12, 25), "arrival", True))
        self.assertEqual(missing_days(TODAY, loaded),
                         [(date(2026, 12, 25), "cargo-arrivals")])


class RowsForTest(unittest.TestCase):
    def test_reply_becomes_rows(self):
        data = [{"date": "2026-12-25", "list": [
            {"time": "00:15", "flight": [{"no": "UA 821", "airline": "UAL"}],
             "status": "Dep 00:18", "destination": ["LAX"]}]}]
        flights = rows_for(date(2026, 12, 25), "passenger-departures", data)
        self.assertEqual(len(flights), 1)


if __name__ == "__main__":
    unittest.main()
