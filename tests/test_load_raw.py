import json

import duckdb

from pipeline.load_raw import load_fx_file, load_order_files, setup

CSV = """order_id,customer_id,product_id,quantity,unit_price,currency,status,created_at
ORD-000001,C-0001,P-100,2,25.00,USD,completed,2026-11-01 10:00:00
ORD-000002,,P-101,1,45.00,eur,completed,2026-11-01 11:00:00
"""


def test_order_files_load_once(tmp_path):
    (tmp_path / "orders_2026-11-01.csv").write_text(CSV)
    con = duckdb.connect()
    setup(con)

    assert load_order_files(con, tmp_path) == 1
    # second run finds nothing new, so no duplicate rows
    assert load_order_files(con, tmp_path) == 0
    assert con.execute("select count(*) from raw.orders").fetchone()[0] == 2


def test_raw_layer_keeps_values_as_is(tmp_path):
    (tmp_path / "orders_2026-11-01.csv").write_text(CSV)
    con = duckdb.connect()
    setup(con)
    load_order_files(con, tmp_path)

    row = con.execute(
        "select customer_id, currency from raw.orders where order_id = 'ORD-000002'"
    ).fetchone()
    # cleaning happens in dbt, not at load time
    assert row == (None, "eur")


def test_fx_reload_replaces_dates(tmp_path):
    rows = [{"rate_date": "2026-11-02", "currency": "EUR", "usd_rate": 0.89}]
    path = tmp_path / "fx.json"
    path.write_text(json.dumps(rows))
    con = duckdb.connect()
    setup(con)

    load_fx_file(con, path)
    load_fx_file(con, path)
    assert con.execute("select count(*) from raw.fx_rates").fetchone()[0] == 1
