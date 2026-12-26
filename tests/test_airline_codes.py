import unittest

from app.airline_codes import build, load, two_letter


class AirlineCodesTest(unittest.TestCase):
    def test_table_is_built_from_the_pairs(self):
        flights = [[{"no": "CX 520", "airline": "CPA"}]] * 3 + [[{"no": "ZZ 1", "airline": "ZZZ"}]]
        self.assertEqual(build(flights), {"CPA": "CX"})     # ZZZ was seen only once

    def test_conversion(self):
        table = {"CPA": "CX"}
        self.assertEqual(two_letter("CPA520", table), "CX520")
        self.assertEqual(two_letter("CX520", table), "CX520")
        self.assertEqual(two_letter("QQQ520", table), "QQQ520")

    def test_saved_table_has_common_airlines(self):
        table = load()
        self.assertEqual((table["CPA"], table["UAL"], table["UAE"]), ("CX", "UA", "EK"))


if __name__ == "__main__":
    unittest.main()
