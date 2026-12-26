import unittest
from datetime import date

from app.daily import days_to_fetch, rows_for

TODAY = date(2026, 12, 27)


class DaysToFetchTest(unittest.TestCase):
    def test_empty_database_needs_every_day_and_feed(self):
        missing = days_to_fetch(TODAY, set())
        self.assertEqual(len(missing), 91 * 4)
        self.assertEqual(missing[0][0], date(2026, 9, 27))     # oldest first
        self.assertEqual(missing[-1][0], date(2026, 12, 26))   # yesterday

    def test_recent_days_are_fetched_again_and_gaps_filled(self):
        loaded = {(day, direction, cargo)
                  for day, _ in days_to_fetch(TODAY, set())
                  for direction in ("departure", "arrival")
                  for cargo in (False, True)}
        loaded.remove((date(2026, 11, 1), "arrival", True))
        wanted = days_to_fetch(TODAY, loaded)
        self.assertEqual(wanted[0], (date(2026, 11, 1), "cargo-arrivals"))     # the gap
        self.assertEqual(sorted({day for day, _ in wanted[1:]}),
                         [date(2026, 12, 24), date(2026, 12, 25), date(2026, 12, 26)])


class RowsForTest(unittest.TestCase):
    def test_reply_becomes_rows(self):
        data = [{"date": "2026-12-25", "list": [
            {"time": "00:15", "flight": [{"no": "UA 821", "airline": "UAL"}],
             "status": "Dep 00:18", "destination": ["LAX"]}]}]
        flights = rows_for(date(2026, 12, 25), "passenger-departures", data)
        self.assertEqual(len(flights), 1)


if __name__ == "__main__":
    unittest.main()
