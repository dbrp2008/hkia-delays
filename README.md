# HKIA flight delays

A web app, still being built, that shows how often a flight to or from Hong Kong International Airport (HKG) is late, and by how much.

## Status

You can search a flight number and see how often it was late in the last 3 months. Live status is not built yet, and the site is not online yet.

## Run the website

Needs Python 3, Node.js and a Postgres database address in `.env` (see `.env.example`).

```
pip install -r requirements.txt
npm --prefix frontend install
npm --prefix frontend run build
python -m app.server
```

Then open http://127.0.0.1:5000.

## Collect the data

Needs Python 3. No API key or extra packages.

```
python collect.py
```

It saves one JSON file per day for passenger and cargo flights, departures and arrivals, under `data/raw/`. Days already saved are skipped, so it is safe to run again.

## Data source

Flight data is from Airport Authority Hong Kong, published on [DATA.GOV.HK](https://data.gov.hk/en-data/dataset/aahk-team1-flight-info) under its [terms and conditions](https://data.gov.hk/en/terms-and-conditions).
