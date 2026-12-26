import unittest
from datetime import date, time, timedelta

try:
    from app.server import create_app
except ImportError:          # Flask is not installed for this Python
    create_app = None


def row(day, minutes, direction="departure", cancelled=False):
    return {"id": day, "direction": direction, "is_cargo": False,
            "service_date": date(2026, 12, 1) + timedelta(days=day),
            "scheduled_time": time(10, 0), "flight_no": "XX 101", "airline": "XXX",
            "places": ["LAX"], "delay_minutes": minutes, "cancelled": cancelled}


@unittest.skipIf(create_app is None, "Flask not installed")
class FlightEndpointTest(unittest.TestCase):
    def get(self, url, rows, known=()):
        def query(sql, **params):
            if "number_normalised = :number" in sql:
                return rows
            if "DISTINCT number_normalised" in sql:
                return [{"number": n} for n in known]
            return [{"counted": 500, "late30": 40}]
        return create_app(query).test_client().get(url)

    def test_counts_and_cancellations(self):
        rows = [row(d, m) for d, m in enumerate([0, 15, 30, 45, -5, 0, 0, 0, 0, 0])]
        rows.append(row(20, None, cancelled=True))
        result = self.get("/api/flight?number=xx101", rows).get_json()["results"][0]
        stats = result["stats"]
        self.assertEqual((stats["counted"], stats["late15"], stats["late30"]), (10, 3, 2))
        self.assertEqual(stats["cancelled"], 1)
        self.assertIsNone(result["airline"])

    def test_departures_and_arrivals_stay_apart(self):
        rows = [row(1, 0), row(2, 90, direction="arrival")]
        results = self.get("/api/flight?number=XX101", rows).get_json()["results"]
        self.assertEqual([r["stats"]["counted"] for r in results], [1, 1])

    def test_few_records_adds_airline_figure(self):
        result = self.get("/api/flight?number=XX101", [row(1, 0)]).get_json()["results"][0]
        self.assertEqual(result["airline"], {"code": "XXX", "counted": 500, "late30": 40})

    def test_not_found_suggests_a_close_number(self):
        reply = self.get("/api/flight?number=XX102", [], known=["XX101", "XX900"])
        self.assertEqual(reply.status_code, 404)
        self.assertEqual(reply.get_json()["suggestion"], "XX101")

    def test_not_a_flight_number(self):
        self.assertEqual(self.get("/api/flight?number=hello", []).status_code, 400)


if __name__ == "__main__":
    unittest.main()
