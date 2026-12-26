import unittest
from datetime import date

from app.suggest import suggestions

RECORDS = {"UA821": 90, "CA821": 40, "DA821": 5, "SA821": 2, "UA1821": 80,
           "AU821": 9, "EK383": 90, "EK9": 50}


class SuggestionsTest(unittest.TestCase):
    def test_one_wrong_airline_letter(self):
        # Number must match exactly; busiest first; no more than three.
        self.assertEqual(suggestions("YA821", RECORDS), ["UA821", "CA821", "DA821"])

    def test_wrong_number_in_the_right_airline(self):
        self.assertEqual(suggestions("EK384", RECORDS), ["EK383"])

    def test_equally_close_numbers_come_newest_first(self):
        records = {"HB836": 11, "HB236": 7, "HB353": 80}     # 353 has shuffled digits
        last = {"HB836": date(2026, 10, 22), "HB236": date(2026, 12, 26), "HB353": date(2026, 12, 26)}
        self.assertEqual(suggestions("HB536", records, last), ["HB236", "HB836"])

    def test_missing_digit_still_suggests_one(self):
        self.assertEqual(suggestions("UA182", {"UA1821": 80}), ["UA1821"])

    def test_two_wrong_letters_suggests_nothing(self):
        self.assertEqual(suggestions("QQ821", RECORDS), [])


if __name__ == "__main__":
    unittest.main()
