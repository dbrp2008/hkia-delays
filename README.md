# HKIA flight delays

A web app that shows how often a flight to or from Hong Kong International Airport (HKG) is late, and by how much.

**Live site:** https://hkia-delays.onrender.com (free hosting, so the first visit can take about a minute)

## What it does

- Search a flight number to see how often it was 15+ and 30+ minutes late in the last 3 months, with cancellations counted separately.
- Suggests matching flight numbers as you type, so half a number such as "QF" is enough.
- Gives each search its own address, such as `/flight/EK383`, so a result can be sent to someone. For a stopover flight, `/flight/UA821/to` opens on one part.
- With live status on, also finds flights on today's board that the past records don't have, and a flight's link shows its news in apps such as WhatsApp.
- Keeps departures and arrivals, and passenger and cargo flights, apart.
- When a flight number lands and then carries on, shows both legs under one "via Hong Kong" heading.
- For visiting airlines, shows the likely incoming flight and how often a late arrival made the departure late. The match is inferred from the timetable. With live status on, it also shows today's status of that flight.
- Gives a chance of being 30+ minutes late from past records. For a visiting airline's departure, it updates on the day from how long the incoming flight leaves the plane on the ground. Once an arrival is in the air, the airport's expected time takes over.
- While an arrival should be in the air, shows how far along its route the plane is, from volunteers' receivers. For a visiting airline's departure, it shows the likely incoming plane instead.
- When the live picture is uncertain, links to the flight's FlightAware page.
- Ranks the most and least delayed flights, by share of late flights (30+ minutes for the most delayed, 15+ for the least) or by average delay.
- Shows a banner when the Hong Kong Observatory has a typhoon, rainstorm or thunderstorm warning in force.
- For a return flight of a Hong Kong airline, names the flight out that takes the same plane (from aircraft seen flying both; marked "likely" when seen once or only guessed from the flight numbers) and shows how often the return was late after it left late.
- Collects new flight data every day. Yesterday appears first, marked as still updating, and is refreshed on later runs.

Shows today's status from the airport's live feed, which may be wrong or delayed, with the time the data is from. The airport's network keeps serving old copies, so the site makes it fetch a new one every 5 minutes at most.

## Limits

- About 3 months of history, which is less than one season.
- "Departure time" may mean leaving the gate or taking off. The data doesn't say.
- I tested whether a model using airport weather could predict 30+ minute delays better than each flight's past record. It didn't reliably, so the site doesn't use one.
- The delay chance is an estimate. On 3 weeks it hadn't seen, passenger flights without an incoming flight were late a few points more often than it said. The test of the on-the-day update used real arrival times, so it will do worse with the airport's estimates.
- Planes can't be seen where there are no receivers, such as over oceans, and a few use a different callsign from their flight number.
- The table of how departures fare by time on the ground (`app/chance_bands.json`) is a snapshot.

## How it works

```
airport feed -> daily job (GitHub Actions) -> Postgres (Neon) -> Flask (Render) -> web page (Next.js)
```

## Run the website

Needs Python 3, Node.js and a Postgres database address in `.env` (see `.env.example`). `ADSB_LOL_KEY` is optional: an adsb.lol API key, used for plane positions.

```
pip install -r requirements.txt
npm --prefix frontend install
npm --prefix frontend run build
python -m app.server
```

Then open http://127.0.0.1:5000.

Live status from the airport is shown only when `LIVE_STATUS=on`. Otherwise the page says it is off, and adds the sentence in `LIVE_OFF_REASON` if one is set.

## Collect and load the data

```
python collect.py
python -m app.load
```

The first saves one JSON file per day and feed under `data/raw/`. The second loads them into the database. Both are safe to run again.

## Run the tests

```
python -m unittest
```

To test the delay chance on days it hasn't seen, and to rebuild its table (both need the saved flight files):

```
python -m app.check_chance
python -m app.chance
```

## Data sources

- Flights: Airport Authority Hong Kong, published on [DATA.GOV.HK](https://data.gov.hk/en-data/dataset/aahk-team1-flight-info) under its [terms and conditions](https://data.gov.hk/en/terms-and-conditions).
- Weather warnings: [Hong Kong Observatory](https://www.hko.gov.hk/en/abouthko/opendata_intro.htm).
- Weather used in the model test: [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/).
- Airport city names and positions: [OurAirports](https://ourairports.com/data/).
- Airline names: [Wikidata](https://www.wikidata.org/).
- Plane positions: [adsb.lol](https://adsb.lol) (data under the ODbL licence) and [adsb.fi](https://adsb.fi).
- Which flight a return takes its plane from (`app/return_pairs.json`): [adsb.lol's daily history](https://github.com/adsblol/globe_history_2026), under the ODbL licence, as that file is too. `python -m app.return_pairs 2026-12-23 2026-12-24` rebuilds it; each day is a download of about 3 GB.

This project is not affiliated with any of them.
