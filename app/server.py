"""The web server: two JSON endpoints, plus the built web page.

Run from the project folder:  python -m app.server
"""
import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from time import monotonic

from flask import Flask, g, has_request_context, jsonify, request, send_from_directory

from app import preview
from app.airline_codes import load as load_airline_codes, two_letter
from app.airline_names import load as load_airline_names
from app.chance import EDGES, band_chances, base_chance, load as load_chance_bands
from app.airport_names import label, load as load_airport_names, load_coords, route
from app.daily import REFRESH_DAYS
from app.flight_number import normalise, plain, variants
from app.incoming import BASED_HERE, incoming, through
from app.live import FEED_NAMES, LiveFeed, find
from app.load import connect
from app.pool import ConnectionPool
from app.position import PositionFeed, track
from app.returns import candidates, flown_out
from app.saved_copy import SavedCopy
from app.suggest import for_typing, split, suggestions
from app.stats import FEW, MIN_RANKED, rank, summarise
from app.warnings_hko import Warnings
from collect import DAYS_BACK, HKT

SITE = Path(__file__).resolve().parent.parent / "frontend" / "out"
SLOW_SECONDS = 2    # a request that takes this long is written to the log
LIST_SECONDS = 3600 # how old the list of flight numbers gets before it is renewed
A_YEAR = 365 * 24 * 3600
# The longest wait for the database. A kept connection can be lost without being
# closed, and would otherwise leave a search waiting for ever.
DATABASE_SECONDS = 10

# "IN", not a join: one flight can be saved under "UA878" and "UA878D", and must
# still be counted once.
FLIGHT_ROWS = """
    SELECT f.id, f.direction, f.is_cargo, f.service_date, f.scheduled_time,
           f.flight_no, f.airline, f.places, f.delay_minutes, f.cancelled
    FROM flights f
    WHERE f.id IN (SELECT flight_id FROM flight_numbers WHERE number_normalised = ANY(:numbers))
          AND f.service_date >= :since
    ORDER BY f.service_date, f.scheduled_time
"""


# The listed number without any letter on the end, so "UA 878D" is "UA 878".
PLAIN = r"regexp_replace(flight_no, '([0-9])[A-Z]$', '\1')"


# Every flight with enough records, for all four rankings lists at once.
# greatest() counts an early flight as 0. The FILTER matters: without it, a flight
# with no time (such as a cancelled one) would also count as 0.
RANKING_ROWS = f"""
    SELECT direction, is_cargo, {PLAIN} AS flight_no,
           count(delay_minutes) AS counted,
           count(*) FILTER (WHERE delay_minutes >= 15) AS late15,
           count(*) FILTER (WHERE delay_minutes >= 30) AS late30,
           (avg(greatest(delay_minutes, 0))
                FILTER (WHERE delay_minutes IS NOT NULL))::float AS average,
           mode() WITHIN GROUP (ORDER BY array_to_string(places, ', ')) AS place
    FROM flights
    WHERE service_date >= :since
    GROUP BY 1, 2, 3
    HAVING count(delay_minutes) >= :minimum
"""


# Flights a mistyped number might have meant: the same airline, or the same digits.
NEARBY_NUMBERS = r"""
    SELECT regexp_replace(n.number_normalised, '([0-9])[A-Z]$', '\1') AS number,
           count(DISTINCT f.id) AS records, max(f.service_date) AS last_flown,
           (array_agg(array_to_string(f.places, ', ') ORDER BY f.direction = 'departure' DESC, f.service_date DESC))[1] AS place,
           (array_agg(f.direction ORDER BY f.direction = 'departure' DESC, f.service_date DESC))[1] AS direction
    FROM flight_numbers n JOIN flights f ON f.id = n.flight_id
    WHERE (n.number_normalised LIKE :start OR n.number_normalised LIKE :end)
          AND f.service_date >= :since
    GROUP BY 1
"""


# Every number on record, with its city, for the suggestions shown while typing.
# "own" is false for a number only ever sold on another airline's flight.
KNOWN_NUMBERS = r"""
    SELECT regexp_replace(n.number_normalised, '([0-9])[A-Z]$', '\1') AS number,
           count(DISTINCT f.id) AS records,
           bool_or(n.number_normalised = replace(f.flight_no, ' ', '')) AS own,
           (array_agg(array_to_string(f.places, ', ') ORDER BY f.direction = 'departure' DESC, f.service_date DESC))[1] AS place,
           (array_agg(f.direction ORDER BY f.direction = 'departure' DESC, f.service_date DESC))[1] AS direction
    FROM flight_numbers n JOIN flights f ON f.id = n.flight_id
    WHERE f.service_date >= :since AND NOT (f.direction = 'arrival' AND f.places = ARRAY['HKG'])
    GROUP BY 1
"""


# All of one airline's passenger flights, to match departures with arrivals.
AIRLINE_ROWS = """
    SELECT direction, flight_no, service_date, scheduled_time, places, delay_minutes
    FROM flights
    WHERE flight_no LIKE :prefix AND NOT is_cargo AND service_date >= :since
"""


# A return flight and the neighbouring numbers, one of which flew its plane out.
NEIGHBOUR_ROWS = f"""
    SELECT direction, flight_no, service_date, scheduled_time, places, delay_minutes, cancelled
    FROM flights
    WHERE {PLAIN} = ANY(:numbers) AND NOT is_cargo AND service_date >= :since
"""


# How often flights of one kind were 30+ late: all of them, and one airline's.
TYPICAL = """
    SELECT count(delay_minutes) AS counted,
           count(*) FILTER (WHERE delay_minutes >= 30) AS late30,
           count(delay_minutes) FILTER (WHERE airline = :airline) AS airline_counted,
           count(*) FILTER (WHERE airline = :airline AND delay_minutes >= 30) AS airline_late30
    FROM flights
    WHERE direction = :direction AND is_cargo = :cargo AND service_date >= :since
"""


connections = ConnectionPool(
    lambda: connect(os.environ["DATABASE_URL"].strip(), timeout=DATABASE_SECONDS))


def database_query(sql, **params):
    """Run one query and return dicts. One connection is used per web request.

    The request's queries run in one transaction. Without it, Neon's connection
    pooler can send a query's text and its values to different database sessions,
    so that searches made at the same moment fail.
    """
    if "db" not in g:
        started = monotonic()
        g.db, g.db_kept = connections.begin()
        # Timed apart from the queries, to show which of the two is slow.
        g.db_connect, g.db_queries, g.db_broken = monotonic() - started, 0.0, False
        g.db_for = request.full_path.rstrip("?") if has_request_context() else g.get("job", "background")
    started = monotonic()
    try:
        rows = g.db.run(sql, **params)
    except Exception:
        g.db_broken = True      # don't keep a connection that has just failed
        raise
    g.db_queries += monotonic() - started
    names = [column["name"] for column in g.db.columns]
    return [dict(zip(names, row)) for row in rows]


def without_suffixes(rows):
    """So that "UA 878D" is matched and counted as UA 878."""
    return [{**row, "flight_no": plain(row["flight_no"])} for row in rows]


def create_app(query=database_query, live_feed=None, warnings=None, positions=None):
    """The arguments let the tests use made-up data instead of Neon and the airport.

    Live status is off unless LIVE_STATUS=on, because the airport has not yet
    said whether today's data may be shown.
    """
    app = Flask(__name__, static_folder=None)
    warnings = warnings or Warnings()
    positions = positions or PositionFeed()
    coords = load_coords()
    airline_codes = load_airline_codes()
    airline_names = load_airline_names()
    airports = load_airport_names()
    everyone_by_band = load_chance_bands()
    if live_feed is None and os.environ.get("LIVE_STATUS") == "on":
        live_feed = LiveFeed()

    @app.teardown_appcontext
    def close_database(_error):
        connection = g.pop("db", None)
        if connection is not None:
            started = monotonic()
            connections.give_back(connection, broken=g.db_broken)
            app.logger.warning("database: %s connect %.2f s, queries %.2f s, close %.2f s (%s connection)",
                               g.db_for, g.db_connect, g.db_queries, monotonic() - started,
                               "kept" if g.db_kept else "new")

    @app.before_request
    def start_clock():
        g.started = monotonic()

    @app.after_request
    def note_slow(response):
        seconds = monotonic() - g.get("started", monotonic())
        if seconds >= SLOW_SECONDS:
            app.logger.warning("slow: %s took %.1f s", request.full_path, seconds)
        return response

    def since():
        # The page says "last 3 months", so older rows are not counted.
        return datetime.now(HKT).date() - timedelta(days=DAYS_BACK)

    def read_number(text):
        """"cpa 520" becomes "CX520". None if it isn't a flight number."""
        number = normalise(text[:20])
        return two_letter(number, airline_codes) if number else None

    def airline_record(airline, direction, is_cargo):
        """How all of one airline's flights of one kind did."""
        name = airline_names.get(airline)
        record = query(
            "SELECT count(delay_minutes) AS counted, "
            "count(*) FILTER (WHERE delay_minutes >= 30) AS late30 "
            "FROM flights WHERE airline = :airline AND direction = :direction "
            "AND is_cargo = :cargo AND service_date >= :since",
            airline=airline, direction=direction, cargo=is_cargo, since=since())[0]
        return {"code": airline, **({"name": name} if name else {}), **record}

    def usual_chance(stats, airline, direction, is_cargo):
        typical = query(TYPICAL, airline=airline, direction=direction,
                        cargo=is_cargo, since=since())[0]
        return base_chance(
            (stats["late30"], stats["counted"]),
            (typical["airline_late30"], typical["airline_counted"]),
            (typical["late30"], typical["counted"]))

    readers = ThreadPoolExecutor(max_workers=8)     # for reading today's boards

    def ask_boards(wanted):
        """Start reading today's boards, without waiting for them.

        They are read at the same time as each other, so four take about as long
        as one, and the caller can ask the database in the meantime.
        """
        if live_feed is None:
            return {}
        today = datetime.now(HKT).date().isoformat()
        return {key: readers.submit(live_feed.get, today, FEED_NAMES[key]) for key in wanted}

    def today_entries(number, replies):
        """The flight on today's board: {(direction, is_cargo): entries}."""
        found = {}
        for (direction, is_cargo), reply in replies.items():
            try:
                data = reply.result()[0]
            except OSError:
                continue  # the past records are still worth showing
            entries = [e for e in find(data, number)
                       if direction != "arrival" or e["places"] != ["HKG"]]
            if entries:
                found[(direction, is_cargo)] = entries
        return found

    def named(result, number):
        # The number typed can be a codeshare: another airline's number for this flight.
        if normalise(result["flight_no"]) != number:
            result["redirected_from"] = " ".join(split(number))
        return result

    def from_board(number, direction, is_cargo, entries):
        """A result for a flight that the past records don't have."""
        today = datetime.now(HKT).date().isoformat()
        entry = next((e for e in entries if e["date"] == today), entries[-1])
        stats = summarise([])
        return named({
            "direction": direction,
            "cargo": is_cargo,
            "flight_no": entry["flight_no"],
            "stops": [label(code, airports) for code in entry["places"]],
            "scheduled": entry["scheduled"],
            "stats": stats,
            "airline": airline_record(entry["airline"], direction, is_cargo),
            "chance": usual_chance(stats, entry["airline"], direction, is_cargo),
            "incoming": None,
            "flown_out": None,
        }, number)

    def look_up(number):
        """Everything a search shows, or None if the flight is unknown."""
        # Which boards will be needed depends on the records, but waiting to find
        # out would add the airport's time to the database's. The page asks for
        # the others straight afterwards anyway, and they are then ready.
        asked = ask_boards(FEED_NAMES)
        rows = without_suffixes(query(FLIGHT_ROWS, numbers=variants(number), since=since()))
        # An "arrival from Hong Kong" is a flight that turned back, not an arrival
        # anyone would look up.
        rows = [r for r in rows if r["direction"] != "arrival" or r["places"] != ["HKG"]]
        # Departures, arrivals, passenger and cargo are never mixed together.
        groups = {}
        for row in rows:
            groups.setdefault((row["direction"], row["is_cargo"]), []).append(row)

        # The past records can miss what is happening today: a new flight, or a
        # number now running the other way. So look on today's board for what they
        # lack. A direction with no timed flight (only cancellations) counts as lacking.
        known = {key for key, group in groups.items() if summarise(group)["counted"]}
        board = today_entries(number, {key: reply for key, reply in asked.items() if key not in known})
        if board:
            # An empty record that isn't running today would only confuse.
            groups = {key: group for key, group in groups.items() if key in known or key in board}
        if not groups and not board:
            return None

        results = [from_board(number, *key, entries)
                   for key, entries in board.items() if key not in groups]
        for (direction, is_cargo), group in sorted(groups.items(), key=lambda g_: -len(g_[1])):
            latest = group[-1]
            result = {
                "direction": direction,
                "cargo": is_cargo,
                "flight_no": latest["flight_no"],
                "stops": [label(code, airports) for code in latest["places"]],   # in the order flown
                "scheduled": latest["scheduled_time"].strftime("%H:%M"),
                "stats": summarise(group),
                "airline": None,
            }
            if result["stats"]["counted"] < FEW:
                result["airline"] = airline_record(latest["airline"], direction, is_cargo)
            named(result, number)
            result["chance"] = usual_chance(result["stats"], latest["airline"], direction, is_cargo)
            result["incoming"] = None
            code = latest["flight_no"].split()[0]
            # No incoming flight is guessed for Hong Kong's airlines, so don't load
            # all their flights: CX alone is over 30,000 rows.
            if direction == "departure" and not is_cargo and code not in BASED_HERE:
                others = without_suffixes(query(AIRLINE_ROWS, prefix=code + " %", since=since()))
                found = incoming(others, latest["flight_no"])
                if found:
                    found["place"] = route(found.pop("places"), "arrival", airports)
                    found["edges"] = EDGES
                    found["chances"] = band_chances(found.pop("bands"), result["chance"], everyone_by_band)
                result["incoming"] = found
            result["flown_out"] = None
            numbers = candidates(latest["flight_no"])
            if direction == "arrival" and not is_cargo and numbers:
                found = flown_out(without_suffixes(query(NEIGHBOUR_ROWS, numbers=numbers, since=since())),
                                  latest["flight_no"], coords)
                if found:
                    found["place"] = route(found.pop("places"), "departure", airports)
                result["flown_out"] = found
            results.append(result)
        # A number that lands and then carries on gets one heading over its two records.
        headings = []
        for cargo in sorted({r["cargo"] for r in results}):
            both = [r for r in results if r["cargo"] == cargo]
            if len(both) != 2 or both[0]["flight_no"] != both[1]["flight_no"]:
                continue
            found = through([r for r in rows if r["is_cargo"] == cargo
                             and r["flight_no"] == both[0]["flight_no"]])
            if not found:
                continue
            arrival, departure = found
            headings.append({
                "cargo": cargo,
                "flight_no": departure["flight_no"],
                "from": [label(code, airports) for code in arrival["places"]],
                "to": [label(code, airports) for code in departure["places"]],
                "arrives": arrival["scheduled_time"].strftime("%H:%M"),
                "departs": departure["scheduled_time"].strftime("%H:%M"),
                "returns": arrival["places"][0] == departure["places"][-1],
            })
        # For those, show the arrival first, as it is flown first.
        joined = {h["cargo"] for h in headings}
        results.sort(key=lambda r: r["cargo"] in joined and r["direction"] == "departure")
        for result in results:
            if result["cargo"] in joined:
                result["leg"] = 1 if result["direction"] == "arrival" else 2
        return {"number": number, "results": results, "through": headings}

    @app.get("/api/flight")
    def flight():
        number = read_number(request.args.get("number", ""))
        if not number:
            return jsonify(error="format"), 400
        found = look_up(number)
        if found:
            return jsonify(found)
        airline, digits = split(number)
        known = {r["number"]: r for r in query(
            NEARBY_NUMBERS, start=airline + "%", end="%" + digits, since=since())}
        offers = []
        for near in suggestions(number, {n: r["records"] for n, r in known.items()},
                                {n: r["last_flown"] for n, r in known.items()}):
            code, rest = split(near)
            way = "to" if known[near]["direction"] == "departure" else "from"
            cities = route(known[near]["place"].split(", "), known[near]["direction"], airports)
            offers.append({"number": f"{code} {rest}", "place": f"{way} {cities}"})
        return jsonify(error="not_found", suggestions=offers), 404

    # The whole list is sent once and filtered in the browser, so that typing never
    # waits for the database.
    @app.get("/api/numbers")
    def numbers():
        # The codes let "CPA5" be matched the same way as "CX5".
        reply = jsonify(numbers=saved_numbers.get(), codes=airline_codes)
        reply.cache_control.max_age = LIST_SECONDS
        return reply

    @app.get("/api/live")
    def live():
        if live_feed is None:
            return jsonify(error="off"), 404
        number = normalise(request.args.get("number", "")[:20])
        key = (request.args.get("direction"), request.args.get("cargo") == "true")
        if not number or key not in FEED_NAMES:
            return jsonify(error="format"), 400
        today = datetime.now(HKT).date().isoformat()
        try:
            data, checked, as_of = live_feed.get(today, FEED_NAMES[key])
        except OSError:
            return jsonify(error="unavailable"), 502
        return jsonify(today=today, checked=checked, as_of=as_of, flights=find(data, number))

    # The plane bar. It needs the live feed to know whether a flight should be flying.
    @app.get("/api/position")
    def position():
        if live_feed is None:
            return jsonify(error="off"), 404
        number = normalise(request.args.get("number", "")[:20])
        key = (request.args.get("direction"), request.args.get("cargo") == "true")
        if not number or key not in FEED_NAMES:
            return jsonify(error="format"), 400
        now = datetime.now(HKT)
        try:
            data = live_feed.get(now.date().isoformat(), FEED_NAMES[key])[0]
            return jsonify(track(find(data, number), key[0], now, coords, positions))
        except OSError:
            return jsonify(error="unavailable"), 502

    # Whether today's status is switched on. If not, the page says so, with the
    # reason in LIVE_OFF_REASON if one is set.
    @app.get("/api/status")
    def status():
        if live_feed is not None:
            return jsonify(live=True)
        return jsonify(live=False, reason=os.environ.get("LIVE_OFF_REASON", "").strip())

    @app.get("/api/warnings")
    def weather_warnings():
        current = warnings.current()
        if current is None:
            return jsonify(error="unavailable"), 502
        return jsonify(warnings=current)

    @app.get("/api/rankings")
    def rankings():
        direction = request.args.get("direction")
        cargo = request.args.get("cargo")
        sort = request.args.get("sort")
        if (direction not in ("departure", "arrival") or cargo not in ("true", "false")
                or sort not in ("share", "average")):
            return jsonify(error="format"), 400
        rows = saved_rankings.get()[direction, cargo == "true"]
        worst, best = rank(rows, sort)      # the sort is done here, from the same rows
        return jsonify(ranked=len(rows), minimum=MIN_RANKED, worst=worst, best=best)

    def load_numbers():
        found = []
        for row in for_typing(query(KNOWN_NUMBERS, since=since())):
            way = "to" if row["direction"] == "departure" else "from"
            cities = route(row["place"].split(", "), row["direction"], airports)
            found.append([" ".join(split(row["number"])), f"{way} {cities}"])
        return found

    def load_rankings():
        """The flights that can be ranked, as {(direction, cargo): rows}."""
        found = {(direction, cargo): [] for direction in ("departure", "arrival")
                 for cargo in (False, True)}
        for row in query(RANKING_ROWS, since=since(), minimum=MIN_RANKED):
            row = dict(row)
            direction, cargo = row.pop("direction"), row.pop("is_cargo")
            row["place"] = route(row["place"].split(", "), direction, airports)
            found[direction, cargo].append(row)
        return found

    def load_summary():
        """The latest day's departures in a few figures, or None with no records."""
        rows = query(
            "SELECT service_date, scheduled_time, delay_minutes, cancelled FROM flights "
            "WHERE direction = 'departure' AND NOT is_cargo AND service_date = "
            "(SELECT max(service_date) FROM flights "
            " WHERE direction = 'departure' AND NOT is_cargo)")
        if not rows:
            return None
        figures = summarise(rows)
        del figures["recent"]
        # A recent day is fetched again each run, so say how much is still to come.
        day = rows[0]["service_date"]
        recent = day >= datetime.now(HKT).date() - timedelta(days=REFRESH_DAYS)
        figures["pending"] = sum(1 for r in rows if recent and r["delay_minutes"] is None
                                 and not r["cancelled"])
        return {"date": rows[0]["service_date"].isoformat(), **figures}

    def on_its_own(load, job):
        """So that load() can run in the background, with its own database connection."""
        def run():
            with app.app_context():
                g.job = job
                return load()
        return run

    # Every summary request renews the copy. That also wakes a sleeping database
    # while the visitor is still typing their flight number.
    saved_summary = SavedCopy(on_its_own(load_summary, "refresh of summary"))
    saved_numbers = SavedCopy(on_its_own(load_numbers, "refresh of numbers"), max_age=LIST_SECONDS)
    # The records change once a day, so an hour-old copy is as good as a new one.
    saved_rankings = SavedCopy(on_its_own(load_rankings, "refresh of rankings"), max_age=LIST_SECONDS)

    @app.get("/api/summary")
    def summary():
        figures = saved_summary.get()
        if figures is None:
            return jsonify(error="empty"), 404
        return jsonify(figures)

    def from_a_robot():
        """Is this an app fetching the page to draw a link preview?"""
        return preview.ROBOTS.search(request.user_agent.string)

    def with_tags(title=preview.NAME, description=preview.ABOUT):
        page = (SITE / "index.html").read_text(encoding="utf-8")
        return preview.add_tags(page, title, description)

    def flight_preview(address):
        """(title, description) for the address /flight/<address>."""
        typed, part = re.fullmatch(r"(.*?)(?:/(from|to))?/*", address).groups()
        number = read_number(typed)
        found = look_up(number) if number else None
        if not found:
            return preview.NAME, preview.ABOUT
        results = found["results"]
        direction = {"from": "arrival", "to": "departure"}.get(part)
        results = [r for r in results if r["direction"] == direction] or results
        board = today_entries(number, ask_boards({(r["direction"], r["cargo"]) for r in results}))
        return preview.describe(results, board, datetime.now(HKT).date(), live=live_feed is not None)

    # Addresses the page gives itself. All are the same page, which reads them.
    @app.get("/flight/<path:address>")
    def shared_flight(address):
        if from_a_robot():
            try:
                return with_tags(*flight_preview(address))
            except Exception:       # a plain page beats an error page
                app.logger.exception("link preview failed")
        return send_from_directory(SITE, "index.html")

    @app.get("/")
    @app.get("/rankings")
    def home():
        if from_a_robot():
            return with_tags()
        # A timer visits "/" every few minutes to keep the server awake. That also
        # keeps the weather warnings fresh, so visitors don't wait for them.
        warnings.refresh_soon()
        # Only the first time after a start: asking the database every few minutes
        # would never let it sleep.
        saved_summary.fill_soon()
        saved_numbers.fill_soon()
        saved_rankings.fill_soon()
        return send_from_directory(SITE, "index.html")

    @app.get("/<path:path>")
    def site(path):
        # Next puts a code made from the contents in these names, so a changed file
        # gets a new name and a browser can keep its copy without asking again.
        # Everything else, the page included, is sent as "no-cache": check first.
        if path.startswith("_next/static/"):
            reply = send_from_directory(SITE, path, max_age=A_YEAR)
            reply.cache_control.immutable = True
            return reply
        return send_from_directory(SITE, path)

    return app


if __name__ == "__main__":
    from dotenv import load_dotenv

    load_dotenv()
    # 127.0.0.1 means only this computer can reach it.
    create_app().run(host="127.0.0.1", port=5000)
