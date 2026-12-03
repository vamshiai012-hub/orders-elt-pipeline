"""Pull daily exchange rates (base USD) from the free Frankfurter API.

The API only publishes rates on working days, so weekends are missing.
We handle that later in dbt by using the most recent rate (an ASOF join).
"""
import json
import time
from datetime import date
from pathlib import Path

import requests

API_URL = "https://api.frankfurter.dev/v1/{start}..{end}"
SYMBOLS = ["EUR", "GBP", "INR", "CAD"]


def fetch_rates(start: date, end: date, retries: int = 3) -> list[dict]:
    """Return one row per (date, currency) with the rate for 1 USD."""
    url = API_URL.format(start=start.isoformat(), end=end.isoformat())
    params = {"base": "USD", "symbols": ",".join(SYMBOLS)}

    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, params=params, timeout=20)
            resp.raise_for_status()
            break
        except requests.RequestException as err:
            if attempt == retries:
                raise
            wait = 2**attempt
            print(f"FX API call failed ({err}), retrying in {wait}s")
            time.sleep(wait)

    payload = resp.json()
    rows = []
    for rate_date, rates in payload["rates"].items():
        for currency, rate in rates.items():
            rows.append({"rate_date": rate_date, "currency": currency, "usd_rate": rate})
    return rows


def save_rates(rows: list[dict], out_dir: Path, start: date, end: date) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"fx_{start.isoformat()}_{end.isoformat()}.json"
    path.write_text(json.dumps(rows, indent=2))
    return path
