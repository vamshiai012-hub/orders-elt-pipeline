"""Run the whole pipeline: extract -> load -> transform (dbt) -> test.

    python -m pipeline.run                 # use dates from the files in data/raw
    python -m pipeline.run --skip-fx       # offline: reuse FX files already in data/fx
    python -m pipeline.run --step load     # run a single step (used by the Airflow DAG)
"""
import argparse
import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import duckdb

from pipeline.extract_fx import fetch_rates, save_rates
from pipeline.load_raw import load_fx_file, load_order_files, setup

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
FX_DIR = ROOT / "data" / "fx"
DB_PATH = ROOT / "warehouse.duckdb"
DBT_DIR = ROOT / "dbt"


def order_date_range() -> tuple[date, date]:
    days = [
        date.fromisoformat(m.group(1))
        for p in RAW_DIR.glob("orders_*.csv")
        if (m := re.search(r"orders_(\d{4}-\d{2}-\d{2})\.csv", p.name))
    ]
    if not days:
        sys.exit(f"No order files in {RAW_DIR}. Run scripts/make_sample_orders.py first.")
    # start a few days early so a weekend at the start still has a rate to fall back on
    return min(days) - timedelta(days=4), max(days)


def step_extract() -> None:
    start, end = order_date_range()
    rows = fetch_rates(start, end)
    path = save_rates(rows, FX_DIR, start, end)
    print(f"saved {len(rows)} fx rows to {path.name}")


def step_load() -> None:
    with duckdb.connect(str(DB_PATH)) as con:
        setup(con)
        new = load_order_files(con, RAW_DIR)
        for fx_file in sorted(FX_DIR.glob("fx_*.json")):
            load_fx_file(con, fx_file)
        print(f"{new} new order file(s) loaded")


def step_transform() -> None:
    sys.stdout.flush()  # keep our log lines before dbt's output
    cmd = ["dbt", "build", "--project-dir", str(DBT_DIR), "--profiles-dir", str(DBT_DIR)]
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        sys.exit("dbt build failed - check the test output above")


STEPS = {"extract": step_extract, "load": step_load, "transform": step_transform}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--step", choices=STEPS)
    parser.add_argument("--skip-fx", action="store_true", help="do not call the FX API")
    args = parser.parse_args()

    if args.step:
        STEPS[args.step]()
        return
    if not args.skip_fx:
        step_extract()
    step_load()
    step_transform()


if __name__ == "__main__":
    main()
