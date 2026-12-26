import unittest

from app.suggest import suggestions

RECORDS = {"UA821": 90, "CA821": 40, "DA821": 5, "SA821": 2, "UA1821": 80,
           "AU821": 9, "EK383": 90, "EK9": 50}


class SuggestionsTest(unittest.TestCase):
    def test_one_wrong_airline_letter(self):
        # Number must match exactly; busiest first; no more than three.
        self.assertEqual(suggestions("YA821", RECORDS), ["UA821", "CA821", "DA821"])

    def test_wrong_number_in_the_right_airline(self):
        self.assertEqual(suggestions("EK384", RECORDS), ["EK383"])

    def test_two_wrong_letters_suggests_nothing(self):
        self.assertEqual(suggestions("QQ821", RECORDS), [])


if __name__ == "__main__":
    unittest.main()
