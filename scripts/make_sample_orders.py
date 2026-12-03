"""Generate sample order files, one CSV per day, like a store system would drop them.

The data is fake, but it has the same problems real exports have:
duplicate rows, missing customer ids, negative amounts and mixed-case currency codes.
That way the cleaning steps in the pipeline actually have something to do.

Usage:
    python scripts/make_sample_orders.py --start 2026-11-01 --days 7
"""
import argparse
import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

CURRENCIES = ["USD", "USD", "USD", "EUR", "GBP", "INR", "CAD"]
PRODUCTS = {
    "P-100": ("Wireless Mouse", 25),
    "P-101": ("USB-C Hub", 45),
    "P-102": ("Laptop Stand", 39),
    "P-103": ("Mechanical Keyboard", 89),
    "P-104": ("27in Monitor", 249),
    "P-105": ("Webcam", 59),
}
STATUSES = ["completed", "completed", "completed", "shipped", "cancelled", "refunded"]


def make_day(day: date, n_orders: int, rng: random.Random, start_id: int) -> list[dict]:
    rows = []
    for i in range(n_orders):
        product_id = rng.choice(list(PRODUCTS))
        _, base_price = PRODUCTS[product_id]
        qty = rng.randint(1, 4)
        currency = rng.choice(CURRENCIES)
        created = datetime.combine(day, datetime.min.time()) + timedelta(
            minutes=rng.randint(0, 24 * 60 - 1)
        )
        rows.append(
            {
                "order_id": f"ORD-{start_id + i:06d}",
                "customer_id": f"C-{rng.randint(1, 400):04d}",
                "product_id": product_id,
                "quantity": qty,
                "unit_price": round(base_price * rng.uniform(0.9, 1.1), 2),
                "currency": currency,
                "status": rng.choice(STATUSES),
                "created_at": created.isoformat(sep=" "),
            }
        )

    # messy rows, roughly 3-4% of the file
    for _ in range(max(1, n_orders // 40)):
        rows.append(dict(rng.choice(rows)))  # exact duplicate
    bad = rng.choice(rows)
    bad["customer_id"] = ""  # missing customer
    bad = rng.choice(rows)
    bad["unit_price"] = -abs(bad["unit_price"])  # negative price
    bad = rng.choice(rows)
    bad["currency"] = bad["currency"].lower()  # 'eur' instead of 'EUR'
    rng.shuffle(rows)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="2026-11-01")
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--out", default="data/raw")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rng = random.Random(args.seed)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    start = date.fromisoformat(args.start)
    next_id = 1

    for d in range(args.days):
        day = start + timedelta(days=d)
        n = rng.randint(120, 220)
        rows = make_day(day, n, rng, next_id)
        next_id += n
        path = out / f"orders_{day.isoformat()}.csv"
        with path.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        print(f"wrote {path} ({len(rows)} rows)")


if __name__ == "__main__":
    main()
