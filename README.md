# Orders ELT Pipeline

A small, end-to-end batch pipeline that takes daily order files from a store system,
converts every order to USD using live exchange rates, and builds clean reporting
tables for a dashboard.

It's the same pattern I use at work (raw files → warehouse → dbt models → tests → BI),
scaled down so it runs on a laptop in under a minute.

```
 data/raw/orders_*.csv ─┐
                        ├─► load_raw.py ─► DuckDB  raw.*  ─► dbt ─► staging.* ─► marts.*  ─► Power BI
 Frankfurter FX API ────┘   (incremental)                   (tests)             fct_orders
                                                                                daily_revenue
                                                                                orders_rejected
        Airflow DAG included (dags/orders_daily.py); GitHub Actions runs tests + the full pipeline on every push
```

## What it does

1. **Extract** – downloads daily USD exchange rates (EUR, GBP, INR, CAD) from the free
   [Frankfurter API](https://frankfurter.dev), with retries if the call fails.
2. **Load** – loads new order CSVs and the rates into a `raw` schema in DuckDB *as-is*.
   A `load_log` table remembers which files are already in, so running it twice
   does not double the data.
3. **Transform (dbt)**
   - `stg_orders` – fixes types, trims text, upper-cases currency codes, removes duplicate
     orders and flags bad rows (missing customer, negative price, etc.) instead of silently dropping them.
   - `fct_orders` – valid orders with `amount_usd`. Rates aren't published on weekends,
     so it uses an **ASOF join** to pick the latest rate on or before the order date.
   - `orders_rejected` – every row we couldn't use, with the reason.
   - `daily_revenue` – one row per day: orders, customers, revenue, refunds, cancellations.
4. **Test** – dbt tests (unique / not null / accepted values / no negative revenue) run as
   part of `dbt build`, so bad data stops the pipeline instead of reaching the dashboard.

## Run it

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python scripts/make_sample_orders.py --start 2026-11-01 --days 7   # sample files (already in repo)
python -m pipeline.run                                              # extract + load + dbt build
python -m pipeline.run --skip-fx                                    # same, but offline
```

Look at the results:

```bash
python -c "import duckdb; print(duckdb.connect('warehouse.duckdb').sql('select * from marts.daily_revenue'))"
```

Unit tests: `pytest -q`

## Why these choices

| Choice | Reason |
|---|---|
| Load raw first, clean in dbt (ELT) | Raw data stays untouched, so if a cleaning rule changes I just re-run dbt. |
| DuckDB | Free and local. The SQL is close to Snowflake, so moving to Snowflake would mean a new dbt profile plus small syntax changes (e.g. Snowflake writes the ASOF join with `MATCH_CONDITION`). |
| Flag bad rows instead of deleting them | The business can see what was dropped and fix it at the source. |
| ASOF join for FX | No weekend rates exist; this avoids null USD amounts without copying rates by hand. |
| One Airflow task per step | If the FX API is down, only that task retries. (Locally I run the same steps with `python -m pipeline.run`; the DAG is ready to drop into an Airflow `dags/` folder.) |

## About the data

The order files are **generated** by `scripts/make_sample_orders.py` (fake customers and products)
with real-world problems mixed in on purpose: duplicate rows, missing customer IDs,
negative prices and lower-case currency codes. The exchange rates are real.

## Project layout

```
pipeline/        extract_fx.py, load_raw.py, run.py
dbt/models/      staging/ and marts/ models + schema tests
dags/            Airflow DAG
scripts/         sample data generator
tests/           pytest unit tests
```

## Next things I'd add

- Swap DuckDB for Snowflake (load with `COPY INTO` / Snowpipe from S3).
- Incremental dbt model for `fct_orders` once data gets large.
- Slack alert when `orders_rejected` grows above a threshold.
