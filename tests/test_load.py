import ssl
import unittest
from datetime import datetime
from unittest.mock import patch

from app.flight_number import normalise, plain, variants
from app.load import COLUMNS, connect, flight_row

try:
    import pg8000.native
except ImportError:
    pg8000 = None


class NormaliseTest(unittest.TestCase):
    def test_spellings_of_one_flight_match(self):
        for text in ("GK 028", "GK28", "gk028", "GK 28", " gk 28 "):
            with self.subTest(text=text):
                self.assertEqual(normalise(text), "GK28")

    def test_stray_punctuation_is_ignored(self):
        for text in ("CX-883", "cx.883", '"CX 883"', "'CX883'", "CX\u2013883", "\u201cCX883\u201d"):
            with self.subTest(text=text):
                self.assertEqual(normalise(text), "CX883")

    def test_codes_with_digits(self):
        self.assertEqual(normalise("3V 400"), "3V400")

    def test_a_letter_on_the_end_is_dropped(self):
        for text in ("UA 878D", "ua878d", "UA 878"):
            with self.subTest(text=text):
                self.assertEqual(normalise(text), "UA878")
        self.assertEqual(plain("HX 690R"), "HX 690")
        self.assertIn("UA878D", variants("UA878"))

    def test_not_a_flight_number(self):
        for text in ("", "hello", "123", "CX883/884", "CX883 & QF", "2026-12-27"):
            with self.subTest(text=text):
                self.assertIsNone(normalise(text))


@unittest.skipIf(pg8000 is None, "pg8000 not installed")
class ConnectTest(unittest.TestCase):
    def test_connections_share_settings_that_check_the_certificate(self):
        with patch("pg8000.native.Connection") as made:
            for _ in range(2):
                connect("postgresql://name:word@db.example/flights")
        first, second = [call.kwargs["ssl_context"] for call in made.call_args_list]
        self.assertIs(first, second)
        self.assertEqual((first.verify_mode, first.check_hostname), (ssl.CERT_REQUIRED, True))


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
