import unittest

from app.airline_names import load, pick


def match(icao="UAL", iata="UA", ended="", links="50", name="United Airlines"):
    return {"icao": icao, "iata": iata, "ended": ended, "links": links, "name": name}


class PickTest(unittest.TestCase):
    CODES = {"UAL": "UA"}

    def test_a_closed_airline_or_another_one_with_the_code_is_left_out(self):
        rows = [match(name="Old Airline", ended="1990-01-01", links="90"),
                match(name="Other Airline", iata="ZZ", links="90"), match()]
        self.assertEqual(pick(rows, self.CODES), {"UAL": "United Airlines"})

    def test_the_better_known_of_two_wins(self):
        rows = [match(name="United Cargo", links="3"), match(), match(name="Small One", links="1")]
        self.assertEqual(pick(rows, self.CODES), {"UAL": "United Airlines"})

    def test_no_sure_match_means_no_name(self):
        self.assertEqual(pick([match(iata="")], self.CODES), {})


class LoadTest(unittest.TestCase):
    def test_names_added_by_hand_are_there_too(self):
        self.assertEqual(load()["HGB"], "Greater Bay Airlines")
        self.assertEqual(load()["UAL"], "United Airlines")


if __name__ == "__main__":
    unittest.main()
