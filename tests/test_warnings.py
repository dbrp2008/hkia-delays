import unittest

from app.warnings_hko import Warnings, in_force, level

# Shaped like the example in HKO's documentation (not real data).
SAMPLE = {
    "WHOT": {"name": "Very Hot Weather Warning", "code": "WHOT", "actionCode": "ISSUE"},
    "WRAIN": {"name": "Rainstorm Warning Signal", "code": "WRAINR", "type": "Red", "actionCode": "ISSUE"},
    "WTCSGNL": {"name": "Tropical Cyclone Warning Signal", "code": "TC3",
                "type": "Strong Wind Signal No. 3", "actionCode": "ISSUE"},
    "WTS": {"name": "Thunderstorm Warning", "code": "WTS", "actionCode": "CANCEL"},
}


class WarningsTest(unittest.TestCase):
    def test_keeps_only_flight_warnings_in_force(self):
        self.assertEqual(in_force(SAMPLE),
                         [{"name": "Strong Wind Signal No. 3", "level": 2},
                          {"name": "Red Rainstorm Warning Signal", "level": 3}])

    def test_levels(self):
        codes = ["TC1", "WTS", "WRAINA", "TC3", "TC8NE", "TC9", "TC10", "WRAINB"]
        self.assertEqual([level(c) for c in codes], [1, 1, 1, 2, 3, 3, 3, 3])

    def test_no_warnings(self):
        self.assertEqual(in_force({}), [])

    def test_reply_is_reused_and_failure_is_none(self):
        calls, now = [], [0]

        def fetcher():
            calls.append(1)
            if len(calls) > 1:
                raise OSError("down")
            return SAMPLE

        warnings = Warnings(fetcher=fetcher, clock=lambda: now[0])
        warnings.current()
        self.assertEqual(len(warnings.current()), 2)
        self.assertEqual(len(calls), 1)
        now[0] = 301
        self.assertIsNone(warnings.current())


if __name__ == "__main__":
    unittest.main()
