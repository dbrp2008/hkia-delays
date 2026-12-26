import unittest
from datetime import datetime

from app.flight_number import normalise
from app.load import COLUMNS, flight_row


class NormaliseTest(unittest.TestCase):
    def test_spellings_of_one_flight_match(self):
        for text in ("GK 028", "GK28", "gk028", "GK 28", " gk 28 "):
            with self.subTest(text=text):
                self.assertEqual(normalise(text), "GK28")

    def test_codes_with_digits_and_suffixes(self):
        self.assertEqual(normalise("3V 400"), "3V400")
        self.assertEqual(normalise("CX 162D"), "CX162D")

    def test_not_a_flight_number(self):
        for text in ("", "hello", "123"):
            with self.subTest(text=text):
                self.assertIsNone(normalise(text))


class FlightRowTest(unittest.TestCase):
    def test_departure_after_midnight(self):
        flight = {
            "time": "22:45",
            "flight": [{"no": "UA 821", "airline": "UAL"}, {"no": "NH 7000", "airline": "ANA"}],
            "status": "Dep 02:00 (26/12/2026)",
            "destination": ["LAX"], "terminal": "T1", "gate": "",
        }
        values, numbers = flight_row("departure", False, "2026-12-25", flight)
        row = dict(zip(COLUMNS.split(", "), values))
        self.assertEqual(row["delay_minutes"], 195)
        self.assertEqual(row["actual_at"], datetime(2026, 12, 26, 2, 0))
        self.assertIsNone(row["gate"])
        self.assertFalse(row["cancelled"])
        self.assertEqual(numbers, {"UA821", "NH7000"})

    def test_cancelled_arrival(self):
        flight = {"time": "00:15", "flight": [{"no": "BX 3935", "airline": "ABL"}],
                  "status": "Cancelled", "origin": ["PUS"]}
        values, _ = flight_row("arrival", False, "2026-09-27", flight)
        row = dict(zip(COLUMNS.split(", "), values))
        self.assertTrue(row["cancelled"])
        self.assertIsNone(row["delay_minutes"])
        self.assertEqual(row["places"], ["PUS"])


if __name__ == "__main__":
    unittest.main()
