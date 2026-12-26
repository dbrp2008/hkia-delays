# HKIA flight delays

A web app, still being built, that shows how often a flight to or from Hong Kong International Airport (HKG) is late, and by how much.

## Status

The data collector, delay calculation, database loader and daily job are written. The web app is not built yet.

## Collect the data

Needs Python 3. No API key or extra packages.

```
python collect.py
```

It saves one JSON file per day for passenger and cargo flights, departures and arrivals, under `data/raw/`. Days already saved are skipped, so it is safe to run again.

## Data source

Flight data is from Airport Authority Hong Kong, published on [DATA.GOV.HK](https://data.gov.hk/en-data/dataset/aahk-team1-flight-info) under its [terms and conditions](https://data.gov.hk/en/terms-and-conditions).
