import unittest

from app.delay import delay_minutes

# (block date, scheduled time, status, expected minutes late)
PASSENGER_DEPARTURES = [
    ("2026-12-25", "00:15", "Dep 00:18", 3),
    ("2026-12-25", "18:05", "Dep 18:05", 0),
    ("2026-12-25", "15:55", "Dep 15:26", -29),
    ("2026-12-25", "07:40", "Dep 12:44", 304),
    ("2026-12-25", "22:45", "Dep 02:00 (26/12/2026)", 195),
    ("2026-12-25", "00:05", "Dep 23:59 (24/12/2026)", -6),
    ("2026-12-26", "22:35", "Dep 01:01 (27/12/2026)", 146),
    ("2026-12-27", "01:05", "Est at 04:45", None),
    ("2026-12-27", "18:05", "", None),
    ("2026-12-27", "18:05", "Cancelled", None),
]

# The cases below are copied from saved airport files.
PASSENGER_ARRIVALS = [
    ("2026-09-27", "00:00", "At gate 00:00", 0),
    ("2026-09-27", "00:10", "At gate 00:14", 4),
    ("2026-09-27", "00:05", "At gate 23:56 (26/09/2026)", -9),
    ("2026-09-27", "17:45", "At gate 20:15 (28/09/2026)", 1590),
    ("2026-09-27", "00:15", "Cancelled", None),
    ("2026-09-28", "22:00", "Delayed", None),
]

CARGO_DEPARTURES = [
    ("2026-09-27", "00:15", "Dep 03:34", 199),
    ("2026-09-27", "02:20", "Dep 02:15", -5),
    ("2026-09-27", "07:00", "Dep 04:20 (28/09/2026)", 1280),
    ("2026-10-08", "00:00", "Dep 23:56 (07/10/2026)", -4),
    ("2026-09-27", "11:25", "Delayed", None),
]

CARGO_ARRIVALS = [
    ("2026-09-27", "00:10", "At gate 00:17", 7),
    ("2026-09-27", "00:30", "At gate 00:12", -18),
    ("2026-09-27", "00:05", "At gate 23:14 (26/09/2026)", -51),
    ("2026-09-27", "04:50", "At gate 03:19 (28/09/2026)", 1349),
    ("2026-09-27", "00:45", "Cancelled", None),
]


class DelayMinutesTest(unittest.TestCase):
    def check(self, cases):
        for block_date, time, status, expected in cases:
            with self.subTest(date=block_date, time=time, status=status):
                self.assertEqual(delay_minutes(block_date, time, status), expected)

    def test_passenger_departures(self):
        self.check(PASSENGER_DEPARTURES)

    def test_passenger_arrivals(self):
        self.check(PASSENGER_ARRIVALS)

    def test_cargo_departures(self):
        self.check(CARGO_DEPARTURES)

    def test_cargo_arrivals(self):
        self.check(CARGO_ARRIVALS)

    def test_unknown_status_is_logged(self):
        with self.assertLogs(level="WARNING"):
            self.assertIsNone(delay_minutes("2026-12-25", "10:00", "Diverted"))


if __name__ == "__main__":
    unittest.main()
