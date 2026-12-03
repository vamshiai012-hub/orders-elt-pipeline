"""Load raw files into DuckDB, as-is, without cleaning.

Cleaning happens in dbt. Keeping the raw layer untouched means we can always
re-run the transformations if a rule changes.

Loading is incremental: every file we load is recorded in raw.load_log,
so running the pipeline twice does not create duplicates.
"""
import json
from pathlib import Path

import duckdb


def setup(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("create schema if not exists raw")
    con.execute(
        """
        create table if not exists raw.orders (
            order_id varchar, customer_id varchar, product_id varchar,
            quantity varchar, unit_price varchar, currency varchar,
            status varchar, created_at varchar,
            _source_file varchar, _loaded_at timestamp default current_timestamp
        )
        """
    )
    con.execute(
        """
        create table if not exists raw.fx_rates (
            rate_date date, currency varchar, usd_rate double,
            _loaded_at timestamp default current_timestamp
        )
        """
    )
    con.execute(
        """
        create table if not exists raw.load_log (
            file_name varchar primary key, row_count integer,
            loaded_at timestamp default current_timestamp
        )
        """
    )


def already_loaded(con: duckdb.DuckDBPyConnection) -> set[str]:
    return {r[0] for r in con.execute("select file_name from raw.load_log").fetchall()}


def load_order_files(con: duckdb.DuckDBPyConnection, raw_dir: Path) -> int:
    """Load any order CSVs we have not seen before. Returns number of new files."""
    done = already_loaded(con)
    new_files = sorted(p for p in raw_dir.glob("orders_*.csv") if p.name not in done)

    for path in new_files:
        # all_varchar: keep the raw text exactly as it came in
        con.execute(
            """
            insert into raw.orders
                (order_id, customer_id, product_id, quantity, unit_price,
                 currency, status, created_at, _source_file)
            select *, ? from read_csv(?, header = true, all_varchar = true)
            """,
            [path.name, str(path)],
        )
        n = con.execute(
            "select count(*) from raw.orders where _source_file = ?", [path.name]
        ).fetchone()[0]
        con.execute("insert into raw.load_log (file_name, row_count) values (?, ?)", [path.name, n])
        print(f"loaded {path.name}: {n} rows")

    return len(new_files)


def load_fx_file(con: duckdb.DuckDBPyConnection, path: Path) -> int:
    rows = json.loads(path.read_text())
    if not rows:
        return 0
    # replace any dates we already have, so re-runs stay idempotent
    dates = sorted({r["rate_date"] for r in rows})
    con.execute("delete from raw.fx_rates where rate_date between ? and ?", [dates[0], dates[-1]])
    con.executemany(
        "insert into raw.fx_rates (rate_date, currency, usd_rate) values (?, ?, ?)",
        [(r["rate_date"], r["currency"], r["usd_rate"]) for r in rows],
    )
    print(f"loaded {path.name}: {len(rows)} fx rows")
    return len(rows)
