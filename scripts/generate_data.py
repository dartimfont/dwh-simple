import csv
import random
from datetime import date, timedelta
from pathlib import Path

random.seed(52)

RAW_DIR = Path("data/raw")
RAW_DIR.mkdir(parents=True, exist_ok=True)

N_ORDERS = 15_000
N_CUSTOMERS = 3_000
N_CUSTOMERS_NO_ORDERS = 200

STATUSES = ["paid", "Paid", "PAID",
            "cancelled", "Cancelled", "CANCELLED",
            "pending", "Pending", "PENDING"]
CITIES = ["Moscow", "SPb", "Kazan", "Novosibirsk",
          "Ekaterinburg", "Samara", ""]


def format_date(d: date, fmt: str) -> str:
    if fmt == "iso":
        return d.strftime("%Y-%m-%d")
    if fmt == "ru":
        return d.strftime("%d.%m.%Y")    
    return ""


def max_id_from_csv(path: Path, col: str) -> int:
    if not path.exists():
        return 0

    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        ids = [int(r[col]) for r in reader if r[col].isdigit()]

    return max(ids, default=0)


def file_exists_and_nonempty(path: Path) -> bool:
    return path.exists() and path.stat().st_size > 0


def generate_customers():
    rows = []
    csv_path = RAW_DIR / "customers.csv"
    start_customer_id = max_id_from_csv(csv_path, "customer_id") + 1

    for cid in range(start_customer_id, start_customer_id + N_CUSTOMERS + N_CUSTOMERS_NO_ORDERS):
        city = random.choice(CITIES)
        rows.append([cid, city])

    mode = "a" if file_exists_and_nonempty(csv_path) else "w"
    with open(csv_path, mode, newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if mode == "w":
            w.writerow(["customer_id", "city"])
        w.writerows(rows)
    return start_customer_id, start_customer_id + N_CUSTOMERS


def generate_orders(customer_id_range: tuple[int, int]):
    csv_path = RAW_DIR / "orders.csv"
    start_order_id = max_id_from_csv(csv_path, "order_id") + 1
    cid_min, cid_max = customer_id_range

    rows = []
    start = date(2024, 1, 1)
    end = date(2024, 12, 31)

    for oid in range(start_order_id, start_order_id + N_ORDERS):
        cid = random.randint(cid_min, cid_max - 1)
        pid = random.randint(1, 500)
        d = start + timedelta(days=random.randint(0, (end - start).days))
        fmt = random.choice(["iso", "ru"])
        qty = random.randint(1, 10)
        amount = round(random.uniform(100, 10_000), 2)
        status = random.choice(STATUSES)
        city = random.choice(CITIES)

        if random.random() < 0.04:
            cid = ""

        if random.random() < 0.03:
            pid = ""

        if random.random() < 0.05:
            qty = -qty

        if random.random() < 0.02:
            amount = ""

        date_str = format_date(d, fmt)
        if random.random() < 0.01:
            date_str = ""

        rows.append([oid, cid, pid, date_str, qty, amount, status, city])

    dub_count = int(N_ORDERS * 0.02)
    for _ in range(dub_count):
        src = random.choice(rows)
        dup = src.copy()
        dup[5] = round(random.uniform(100, 10_000), 2)
        dup[6] = random.choice(STATUSES)
        rows.append(dup)

    random.shuffle(rows)

    mode = "a" if file_exists_and_nonempty(csv_path) else "w"
    with open(csv_path, mode, newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if mode == "w":
            w.writerow(["order_id", "customer_id", "product_id", "order_date", 
                        "quantity", "amount", "order_status", "city"])
        w.writerows(rows)


if __name__ == "__main__":
    for _ in range(50):
        cid_min, cid_max = generate_customers()
        generate_orders((cid_min, cid_max))