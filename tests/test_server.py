import os
import tempfile
import unittest
from datetime import date, time, timedelta
from pathlib import Path
from unittest.mock import patch

from app.pool import ConnectionPool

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
    def get(self, url, rows, known=(), airline=(), neighbours=()):
        def query(sql, **params):
            if "number_normalised = ANY" in sql:
                return rows
            if "n.number_normalised LIKE" in sql:
                return [{"number": n, "records": 5, "place": "LAX", "direction": "departure",
                         "last_flown": date(2026, 12, 1)} for n in known]
            if "= ANY(:numbers) AND NOT is_cargo" in sql:     # a return and its neighbours
                return list(neighbours)
            if "flight_no LIKE :prefix" in sql:
                return list(airline)
            if "airline_late30" in sql:       # all flights of this kind, for the chance
                return [{"counted": 500, "late30": 40, "airline_counted": 50, "airline_late30": 5}]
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

    def test_number_that_carries_on_gets_a_heading(self):
        arrivals = [{**row(d, 0, direction="arrival"), "scheduled_time": time(8, 0)} for d in range(5)]
        reply = self.get("/api/flight?number=XX101", arrivals + [row(d, 0) for d in range(5)]).get_json()
        self.assertEqual(reply["through"][0]["flight_no"], "XX 101")
        self.assertEqual([r["leg"] for r in reply["results"]], [1, 2])

    def test_a_slipped_flight_counts_as_the_same_flight(self):
        rows = [row(1, 0), {**row(2, 840), "flight_no": "XX 101D"}]
        result = self.get("/api/flight?number=XX101D", rows).get_json()["results"][0]
        self.assertEqual((result["flight_no"], result["stats"]["counted"], result["stats"]["late30"]), ("XX 101", 2, 1))
        self.assertNotIn("redirected_from", result)

    def test_a_turnback_is_not_shown_as_an_arrival(self):
        back = {**row(2, 0), "flight_no": "XX 101R", "direction": "arrival", "places": ["HKG"]}
        results = self.get("/api/flight?number=XX101", [row(1, 0), back]).get_json()["results"]
        self.assertEqual([r["direction"] for r in results], ["departure"])

    def test_stops_are_in_the_order_flown(self):
        rows = [{**row(1, 0), "places": ["BKK", "DXB"]}]
        stops = self.get("/api/flight?number=XX101", rows).get_json()["results"][0]["stops"]
        self.assertEqual([stop[-4:-1] for stop in stops], ["BKK", "DXB"])

    def test_codeshare_says_where_it_was_redirected_from(self):
        codeshare = self.get("/api/flight?number=YY999", [row(1, 0)]).get_json()["results"][0]
        self.assertEqual((codeshare["flight_no"], codeshare["redirected_from"]), ("XX 101", "YY 999"))
        direct = self.get("/api/flight?number=xx101", [row(1, 0)]).get_json()["results"][0]
        self.assertNotIn("redirected_from", direct)

    def test_every_result_has_a_chance(self):
        never_late = self.get("/api/flight?number=XX101", [row(d, 0) for d in range(40)])
        always_late = self.get("/api/flight?number=XX101", [row(d, 90) for d in range(40)])
        self.assertLess(never_late.get_json()["results"][0]["chance"], 0.05)
        self.assertGreater(always_late.get_json()["results"][0]["chance"], 0.75)

    @patch("app.returns.KNOWN", {"pairs": {"CX 883": "CX 882"}, "once": {}, "varies": []})
    def test_a_checked_return_names_the_flight_out(self):
        back = [{**row(d, 45, direction="arrival"), "flight_no": "CX 883"} for d in range(2, 6)]
        out = [{**row(d, 90), "flight_no": "CX 882"} for d in range(4)]
        result = self.get("/api/flight?number=CX883", back, neighbours=out + back).get_json()["results"][0]
        self.assertEqual(result["flown_out"]["flight_no"], "CX 882")
        self.assertEqual(result["flown_out"]["after_late"], {"late": 4, "total": 4})
        other = self.get("/api/flight?number=XX101", [row(1, 0, direction="arrival")], neighbours=out)
        self.assertIsNone(other.get_json()["results"][0]["flown_out"])

    def test_departure_names_its_incoming_flight(self):
        rows = [row(d, 0) for d in range(12)]
        arrivals = [{**r, "direction": "arrival", "flight_no": "XX 100", "scheduled_time": time(8, 0)} for r in rows]
        result = self.get("/api/flight?number=XX101", rows, airline=rows + arrivals).get_json()["results"][0]
        self.assertEqual(result["incoming"]["flight_no"], "XX 100")
        self.assertEqual(result["incoming"]["otherwise"], {"late": 0, "total": 12})
        chances = result["incoming"]["chances"]
        self.assertEqual(len(chances), 6)
        self.assertGreater(chances[0], chances[-1])     # no time on the ground is worst

    def test_a_local_airlines_flights_are_not_all_loaded(self):
        asked = []

        def query(sql, **params):
            asked.append(sql)
            if "number_normalised = ANY" in sql:
                return [{**row(1, 0), "flight_no": "CX 520", "airline": "CPA"}]
            return [{"counted": 100, "late30": 10, "airline_counted": 50, "airline_late30": 5}]

        create_app(query=query).test_client().get("/api/flight?number=CX520")
        self.assertFalse([sql for sql in asked if "flight_no LIKE :prefix" in sql])

    def test_not_found_suggests_a_close_number(self):
        reply = self.get("/api/flight?number=XX102", [], known=["XX101", "XX900"])
        self.assertEqual(reply.status_code, 404)
        self.assertEqual([s["number"] for s in reply.get_json()["suggestions"]], ["XX 101"])

    def test_not_a_flight_number(self):
        self.assertEqual(self.get("/api/flight?number=hello", []).status_code, 400)


def ranked(number, late30, average, counted=40, late15=None, direction="departure", cargo=False):
    return {"direction": direction, "is_cargo": cargo,
            "flight_no": number, "counted": counted, "late30": late30,
            "late15": late30 if late15 is None else late15,
            "average": average, "place": "LAX"}


@unittest.skipIf(create_app is None, "Flask not installed")
class RankingsEndpointTest(unittest.TestCase):
    ROWS = [ranked("XX 1", 20, 10.0), ranked("XX 2", 5, 50.0), ranked("XX 3", 0, 2.0)]

    def get(self, sort):
        client = create_app(lambda sql, **params: list(self.ROWS)).test_client()
        return client.get(f"/api/rankings?direction=departure&cargo=false&sort={sort}")

    def test_the_two_sorts_can_disagree(self):
        self.assertEqual(self.get("share").get_json()["worst"][0]["flight_no"], "XX 1")
        self.assertEqual(self.get("average").get_json()["worst"][0]["flight_no"], "XX 2")
        self.assertEqual(self.get("share").get_json()["best"][0]["flight_no"], "XX 3")

    def test_least_delayed_counts_15_minutes(self):
        rows = [ranked("XX 1", 0, 1.0, late15=8), ranked("XX 2", 0, 5.0, late15=1)]
        client = create_app(lambda sql, **params: list(rows)).test_client()
        reply = client.get("/api/rankings?direction=departure&cargo=false&sort=share")
        self.assertEqual(reply.get_json()["best"][0]["flight_no"], "XX 2")

    def test_bad_choice_is_rejected(self):
        self.assertEqual(self.get("luck").status_code, 400)

    def test_one_read_answers_every_list(self):
        asked = []
        rows = [*self.ROWS, ranked("XX 9", 30, 60.0, direction="arrival", cargo=True)]

        def query(sql, **params):
            asked.append(sql)
            return rows

        client = create_app(query).test_client()
        address = "/api/rankings?direction={}&cargo={}&sort={}"
        departures = client.get(address.format("departure", "false", "share")).get_json()
        cargo = client.get(address.format("arrival", "true", "average")).get_json()
        none = client.get(address.format("arrival", "false", "share")).get_json()
        self.assertEqual((departures["ranked"], cargo["ranked"], none["ranked"]), (3, 1, 0))
        self.assertEqual(cargo["worst"][0]["flight_no"], "XX 9")
        self.assertEqual(len(asked), 1)


class NoWarnings:
    """Stands in for the Observatory, so opening the home page asks nobody."""

    def refresh_soon(self):
        pass


@unittest.skipIf(create_app is None, "Flask not installed")
class SharedAddressTest(unittest.TestCase):
    def test_a_flight_address_opens_the_page(self):
        with tempfile.TemporaryDirectory() as folder:     # stands in for the built page
            Path(folder, "index.html").write_text("the page", encoding="utf-8")
            with patch("app.server.SITE", Path(folder)):
                client = create_app(query=lambda sql, **params: [], warnings=NoWarnings()).test_client()
                for address in ("/", "/flight/EK383", "/flight/UA821/to", "/rankings"):
                    with self.subTest(address=address), client.get(address) as reply:
                        self.assertEqual((reply.status_code, reply.get_data()), (200, b"the page"))
                with client.get("/nothing-here") as reply:
                    self.assertEqual(reply.status_code, 404)

    def test_the_page_is_checked_each_time_and_its_files_are_kept(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "index.html").write_text("the page", encoding="utf-8")
            Path(folder, "_next", "static").mkdir(parents=True)
            Path(folder, "_next", "static", "a1b2.css").write_text("body {}", encoding="utf-8")
            with patch("app.server.SITE", Path(folder)):
                client = create_app(query=lambda sql, **params: [], warnings=NoWarnings()).test_client()
                for address in ("/", "/flight/EK383", "/index.html"):
                    with self.subTest(address=address), client.get(address) as reply:
                        self.assertEqual(reply.headers["Cache-Control"], "no-cache")
                with client.get("/_next/static/a1b2.css") as reply:
                    self.assertEqual(reply.headers["Cache-Control"], "public, max-age=31536000, immutable")
                # A file that is missing must not be remembered as missing.
                with client.get("/_next/static/gone.css") as reply:
                    self.assertEqual((reply.status_code, reply.headers.get("Cache-Control")), (404, None))


class Board:
    """Stands in for the airport's feed: one flight, on one of the four boards."""

    def __init__(self, feed="passenger-departures", status="Est at 17:30"):
        self.feed, self.status, self.asked = feed, status, []

    def get(self, day, feed):
        self.asked.append(feed)
        flight = {"time": "13:15", "status": self.status, "destination": ["SFO"],
                  "flight": [{"no": "XX 101", "airline": "XXX"}]}
        return ([{"date": day, "list": [flight]}] if feed == self.feed else []), "17:00", "17:00"


def searching(rows, board, url="/api/flight?number=XX101", **headers):
    def query(sql, **params):
        if "number_normalised = ANY" in sql:
            return rows
        if "airline_late30" in sql:
            return [{"counted": 500, "late30": 40, "airline_counted": 50, "airline_late30": 5}]
        if "n.number_normalised LIKE" in sql or "flight_no LIKE" in sql or "ANY(:numbers)" in sql:
            return []
        return [{"counted": 50, "late30": 5}]
    return create_app(query, live_feed=board).test_client().get(url, headers=headers)


@unittest.skipIf(create_app is None, "Flask not installed")
class TodaysBoardTest(unittest.TestCase):
    def test_a_direction_the_records_lack_is_checked(self):
        cancelled = row(1, None, direction="arrival", cancelled=True)
        results = searching([cancelled], Board()).get_json()["results"]
        self.assertEqual([(r["direction"], r["scheduled"]) for r in results], [("departure", "13:15")])
        self.assertEqual((results[0]["stats"]["counted"], results[0]["airline"]["code"]), (0, "XXX"))

    def test_a_flight_with_no_records_is_found_on_the_board(self):
        reply = searching([], Board())
        self.assertEqual((reply.status_code, reply.get_json()["results"][0]["flight_no"]), (200, "XX 101"))
        self.assertEqual(searching([], Board(feed="none")).status_code, 404)

    def test_all_boards_are_read_but_records_come_first(self):
        board = Board()                        # lists it among passenger departures
        results = searching([row(1, 0)], board).get_json()["results"]
        self.assertEqual(sorted(board.asked),
                         ["cargo-arrivals", "cargo-departures", "passenger-arrivals", "passenger-departures"])
        self.assertEqual([(r["scheduled"], r["stats"]["counted"]) for r in results], [("10:00", 1)])

    def test_a_cargo_flight_with_no_records_is_found(self):
        for rows in ([], [row(1, 0)]):
            results = searching(rows, Board(feed="cargo-departures")).get_json()["results"]
            self.assertIn(("departure", True), [(r["direction"], r["cargo"]) for r in results])


@unittest.skipIf(create_app is None, "Flask not installed")
class LinkPreviewTest(unittest.TestCase):
    PAGE = "<head><title>HKG Delay Board</title></head>"

    def fetch(self, agent, rows=(), board=None):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "index.html").write_text(self.PAGE, encoding="utf-8")
            with patch("app.server.SITE", Path(folder)):
                with searching(list(rows), board or Board(), "/flight/XX101", **{"User-Agent": agent}) as reply:
                    return reply.get_data(as_text=True)

    def test_a_robot_is_told_the_news(self):
        page = self.fetch("WhatsApp/2.23")
        self.assertIn("<title>XX 101: 4 h 15 min late on ", page)
        self.assertIn('property="og:description" content="Leaving Hong Kong for ', page)

    def test_a_person_gets_the_plain_page(self):
        self.assertEqual(self.fetch("Mozilla/5.0"), self.PAGE)

    def test_on_time_today_shows_the_record(self):
        rows = [row(d, 90 if d < 5 else 0) for d in range(20)]
        page = self.fetch("facebookexternalhit/1.1", rows, Board(status="Dep 13:20"))
        self.assertIn("<title>XX 101: 30+ min late 25% of the time</title>", page)


@unittest.skipIf(create_app is None, "Flask not installed")
class SummaryTest(unittest.TestCase):
    def test_opening_the_home_page_fetches_the_figures_once(self):
        asked = []

        def query(sql, **params):
            asked.append(sql)
            if "max(service_date)" not in sql:
                return []
            return [{"service_date": date(2026, 1, 1), "scheduled_time": time(9, 0),
                     "delay_minutes": 40, "cancelled": False}]

        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "index.html").write_text("the page", encoding="utf-8")
            with patch("app.server.SITE", Path(folder)), patch("app.saved_copy.threading.Thread", Now):
                client = create_app(query, warnings=NoWarnings()).test_client()
                for _ in range(3):              # a timer visits "/" again and again
                    client.get("/").close()
                self.assertEqual(len(asked), 3)     # figures, number list, rankings: once each
                reply = client.get("/api/summary").get_json()
        self.assertEqual((reply["date"], reply["late30"]), ("2026-01-01", 1))
        self.assertEqual(len(asked), 4)             # a visitor's request renews the figures


class Now:
    """Stands in for a thread: runs the work at once, so the test can count it."""

    def __init__(self, target, daemon):
        self.start = target


@unittest.skipIf(create_app is None, "Flask not installed")
class NumbersTest(unittest.TestCase):
    def test_the_list_is_in_offering_order_and_read_once(self):
        asked = []

        def query(sql, **params):
            asked.append(sql)
            return [{"number": n, "records": records, "own": own, "place": "LAX", "direction": direction}
                    for n, records, own, direction in [("YY9", 80, False, "departure"), ("XX101", 5, True, "arrival"),
                                                       ("XX20", 50, True, "departure")]]

        client = create_app(query).test_client()
        reply = client.get("/api/numbers").get_json()
        self.assertEqual(reply["codes"]["CPA"], "CX")
        found = reply["numbers"]
        self.assertEqual([number for number, _ in found], ["XX 20", "XX 101", "YY 9"])
        self.assertTrue(found[0][1].startswith("to "))
        self.assertTrue(found[1][1].startswith("from "))
        client.get("/api/numbers")
        self.assertEqual(len(asked), 1)


@unittest.skipIf(create_app is None, "Flask not installed")
class StatusTest(unittest.TestCase):
    def status(self, board, **settings):
        with patch.dict(os.environ, {"LIVE_STATUS": "off", **settings}):
            return searching([], board, "/api/status").get_json()

    def test_on_says_nothing_more(self):
        self.assertEqual(self.status(Board()), {"live": True})

    def test_off_gives_the_reason_only_if_one_is_set(self):
        self.assertEqual(self.status(None, LIVE_OFF_REASON=""), {"live": False, "reason": ""})
        self.assertEqual(self.status(None, LIVE_OFF_REASON=" Asked to. "), {"live": False, "reason": "Asked to."})


class DatabaseTest(unittest.TestCase):
    ADDRESS = "/api/rankings?direction=departure&cargo=false&sort=share"

    def ask(self, fails=False):
        """One request, to a server of its own. Returns what the connection was told."""
        ran = []

        class Connection:
            columns = []

            def run(self, sql, **params):
                ran.append(sql.split()[0])
                if fails and sql.split()[0] == "SELECT":
                    raise OSError("network error")
                return []

            def close(self):
                ran.append("closed")

        pool = ConnectionPool(Connection)
        with patch("app.server.connections", pool):
            app = create_app()
            with self.assertLogs(app.logger) as logs:
                app.test_client().get(self.ADDRESS)
        return ran, pool, logs.output

    def test_a_request_runs_in_one_transaction_and_keeps_the_connection(self):
        ran, pool, logs = self.ask()
        self.assertEqual(ran, ["BEGIN", "SELECT", "ROLLBACK"])
        self.assertEqual(len(pool.idle), 1)
        # Connecting and querying are logged apart, so a slow one can be told from the other.
        self.assertRegex(logs[0], r"database: /api/rankings\?.* connect [\d.]+ s, queries "
                                  r"[\d.]+ s, close [\d.]+ s \(new connection\)")

    def test_a_connection_that_failed_is_closed(self):
        ran, pool, _ = self.ask(fails=True)
        self.assertEqual((ran, pool.idle), (["BEGIN", "SELECT", "closed"], []))


if __name__ == "__main__":
    unittest.main()
