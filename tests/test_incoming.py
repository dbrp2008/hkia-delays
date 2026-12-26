import unittest
from datetime import date, time, timedelta

from app.incoming import incoming, pair, through


def flight(direction, number, day, clock, places, delay=0):
    hour, minute = map(int, clock.split(":"))
    return {"direction": direction, "flight_no": number, "service_date": date(2026, 12, 1) + timedelta(days=day),
            "scheduled_time": time(hour, minute), "places": places, "delay_minutes": delay}


def emirates(day):
    """The real Emirates timetable at Hong Kong."""
    return [flight("arrival", "EK 382", day, "14:45", ["DXB"]),
            flight("arrival", "EK 384", day, "17:40", ["DXB", "BKK"]),
            flight("departure", "EK 383", day, "18:05", ["DXB"]),
            flight("departure", "EK 385", day, "21:00", ["BKK", "DXB"]),
            flight("arrival", "EK 380", day, "21:55", ["DXB"]),
            flight("departure", "EK 381", day + 1, "00:35", ["DXB"])]


class PairTest(unittest.TestCase):
    def test_emirates_pairs_by_city_and_time(self):
        found = {d["flight_no"]: a["flight_no"] for a, d in pair(emirates(0))}
        self.assertEqual(found, {"EK 383": "EK 382", "EK 385": "EK 384", "EK 381": "EK 380"})

    def test_short_turns_take_the_earlier_plane(self):
        rows = [flight("arrival", "SQ 874", 0, "11:20", ["SIN"]), flight("arrival", "SQ 882", 0, "12:25", ["SIN"]),
                flight("departure", "SQ 875", 0, "12:30", ["SIN"]), flight("departure", "SQ 883", 0, "14:10", ["SIN"])]
        self.assertEqual([(a["flight_no"], d["flight_no"]) for a, d in pair(rows)],
                         [("SQ 874", "SQ 875"), ("SQ 882", "SQ 883")])


    def test_through_flight_keeps_its_number(self):
        rows = [flight("arrival", "UA 153", 0, "09:35", ["SGN"]), flight("arrival", "UA 152", 0, "19:15", ["LAX"]),
                flight("departure", "UA 152", 0, "21:15", ["SGN"])]
        self.assertEqual([(a["flight_no"], d["flight_no"]) for a, d in pair(rows)], [("UA 152", "UA 152")])


class ThroughTest(unittest.TestCase):
    def test_weekly_flight_is_picked_up_but_a_one_off_is_not(self):
        rows = []
        for week in range(3):
            rows += [flight("arrival", "5X 1", week * 7, "01:00", ["SDF"]),
                     flight("departure", "5X 1", week * 7, "06:00", ["ANC"])]
        self.assertIsNotNone(through(rows))
        self.assertIsNone(through(rows[:2]))


class IncomingTest(unittest.TestCase):
    def test_counts_are_split_by_whether_incoming_was_late(self):
        rows = []
        for day in range(12):
            late = 45 if day < 4 else 0
            rows += [flight("arrival", "TG 638", day, "17:45", ["BKK"], late),
                     flight("departure", "TG 639", day, "18:55", ["BKK"], late)]
        found = incoming(rows, "TG 639")
        self.assertEqual((found["flight_no"], found["ground_minutes"]), ("TG 638", 70))
        self.assertEqual(found["after_late"], {"late": 4, "total": 4})
        self.assertEqual(found["otherwise"], {"late": 0, "total": 8})

    def test_no_guess_for_hong_kong_airlines_or_few_days(self):
        rows = [flight("arrival", "CX 505", 0, "10:00", ["KIX"]), flight("departure", "CX 506", 0, "12:00", ["KIX"])]
        self.assertIsNone(incoming(rows, "CX 506"))
        self.assertIsNone(incoming(emirates(0), "EK 383"))


if __name__ == "__main__":
    unittest.main()
