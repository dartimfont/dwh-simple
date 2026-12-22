import pandas as pd
from sqlalchemy import text
from datetime import datetime

from etl.db import engine


def parse_date(s):
    if not s:
        return None
    s = str(s).strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    return None


def normalize_status(s):
    if not s:
        return None
    
    s = str(s).strip().lower()
    return s if s in ("paid", "cancelled", "pending") else None


def clean_orders() -> pd.DataFrame:
    df = pd.read_sql("SELECT * FROM staging.orders_raw", engine)
    df = df.sort_values("loaded_at").drop_duplicates(
        subset="order_id", keep="last")

    df["order_date_parsed"] = df["order_date"].apply(parse_date)
    df["status_norm"] = df["order_status"].apply(normalize_status)

    bad_mask = (
        df["order_id"].isna()
        | df["customer_id"].isna()
        | df["product_id"].isna()
        | df["order_date_parsed"].isna()
        | df["status_norm"].isna()
        | df["amount"].isna()
        | (df["amount"].astype(str).str.strip() == "")
    )
    
    bad = df[bad_mask]
    if len(bad):
        bad[["order_id"]].assign(reason="invalid_row").to_sql(
            "rejected", engine, schema="staging",
            if_exists="append", index=False)

    good = df[~bad_mask].copy()
    good["order_id"] = good["order_id"].astype("int64")
    good["customer_id"] = good["customer_id"].astype("int64")
    good["amount"] = pd.to_numeric(good["amount"], errors="coerce")
    return good


def clean_customers() -> pd.DataFrame:
    df = pd.read_sql("SELECT * FROM staging.customers_raw", engine)
    df = df.drop_duplicates(subset="customer_id", keep="last")
    df["customer_id"] = pd.to_numeric(df["customer_id"], errors="coerce")
    df = df[df["customer_id"].notna()].copy()
    df["customer_id"] = df["customer_id"].astype("int64")
    return df


def upsert_knot_status(df: pd.DataFrame):
    statuses = df["status_norm"].dropna().unique()
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO dwh.knot_status (status_name)
            VALUES (:s) ON CONFLICT (status_name) DO NOTHING
        """),
            [{"s": s} for s in statuses]
        )


def upsert_anchors(orders: pd.DataFrame, customers: pd.DataFrame):
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO dwh.anchor_order (order_id)
            VALUES (:oid) ON CONFLICT (order_id) DO NOTHING
        """), 
            [{"oid": int(oid)} for oid in orders["order_id"].unique()]
        )
        
        conn.execute(text("""
            INSERT INTO dwh.anchor_customer (customer_id)
            VALUES (:cid) ON CONFLICT (customer_id) DO NOTHING
        """),
            [{"cid": int(cid)} for cid in customers["customer_id"].unique()]
        )


def build_attributes_order_amount(orders: pd.DataFrame):
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE TEMP TABLE tmp_amount (order_id BIGINT, amount NUMERIC) ON COMMIT DROP"
        ))

        conn.execute(
            text("INSERT INTO tmp_amount (order_id, amount) VALUES (:oid, :amount)"),
            [{"oid": int(oid), "amount": float(amount)}
             for oid, amount in orders[["order_id", "amount"]].itertuples(index=False)]
        )

        conn.execute(text("""
            UPDATE dwh.attr_order_amount aoa
            SET valid_to = now()
            FROM tmp_amount ta
            WHERE aoa.order_id = ta.order_id
                AND aoa.valid_to IS NULL
                AND aoa.amount IS DISTINCT FROM ta.amount
        """))

        conn.execute(text("""
            INSERT INTO dwh.attr_order_amount (order_id, amount)
            SELECT ta.order_id, ta.amount
            FROM tmp_amount ta
            LEFT JOIN dwh.attr_order_amount aoa
                ON aoa.order_id = ta.order_id
                AND aoa.valid_to IS NULL
            WHERE aoa.order_id IS NULL
                OR aoa.amount IS DISTINCT FROM ta.amount
        """))


def build_attributes_order_status(orders: pd.DataFrame):
    with engine.begin() as conn:
        status_map = dict(conn.execute(text(
            "SELECT status_name, status_id FROM dwh.knot_status"
        )).fetchall())
    
        conn.execute(text(
            "CREATE TEMP TABLE tmp_status (order_id BIGINT, status_id BIGINT) ON COMMIT DROP"
        ))

        conn.execute(
            text("INSERT INTO tmp_status (order_id, status_id) VALUES (:oid, :sid)"),
            [{"oid": int(oid), "sid": status_map[sn]}
                for oid, sn in orders[["order_id", "status_norm"]].itertuples(index=False)]
        )

        conn.execute(text("""
            UPDATE dwh.attr_order_status aos
            SET valid_to = now()
            FROM tmp_status ts
            WHERE aos.order_id = ts.order_id
                AND aos.valid_to IS NULL
                AND aos.status_id IS DISTINCT FROM ts.status_id
        """))

        conn.execute(text("""
            INSERT INTO dwh.attr_order_status (order_id, status_id)
            SELECT ts.order_id, ts.status_id
            FROM tmp_status ts
            LEFT JOIN dwh.attr_order_status aos
                ON aos.order_id = ts.order_id
                AND aos.valid_to IS NULL
            WHERE aos.order_id IS NULL
                OR aos.status_id IS DISTINCT FROM ts.status_id
        """))


def build_customer_city(customers: pd.DataFrame):
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE TEMP TABLE tmp_city (customer_id BIGINT, city TEXT) ON COMMIT DROP"
        ))

        conn.execute(
            text("INSERT INTO tmp_city (customer_id, city) VALUES (:cid, :city)"),
            [{"cid": int(cid), "city": None if pd.isna(city) or city == "" else city}
             for cid, city in customers[["customer_id", "city"]].itertuples(index=False)]
        )

        conn.execute(text("""
            UPDATE dwh.attr_customer_city atc
            SET valid_to = now()
            FROM tmp_city tc
            WHERE atc.customer_id = tc.customer_id
              AND atc.valid_to IS NULL
              AND atc.city IS DISTINCT FROM tc.city
        """))

        conn.execute(text("""
            INSERT INTO dwh.attr_customer_city (customer_id, city)
            SELECT tc.customer_id, tc.city
            FROM tmp_city tc
            LEFT JOIN dwh.attr_customer_city atc
              ON atc.customer_id = tc.customer_id
             AND atc.valid_to IS NULL
            WHERE atc.customer_id IS NULL
                OR atc.city IS DISTINCT FROM tc.city
        """))

def build_ties(orders: pd.DataFrame):
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO dwh.tie_order_customer (order_id, customer_id)
            VALUES (:oid, :cid)
            ON CONFLICT (order_id) WHERE valid_to IS NULL DO NOTHING
        """), 
            [{"oid": int(oid), "cid": int(cid)} 
             for oid, cid in orders[["order_id", "customer_id"]].itertuples(index=False)]
        )


def main():
    orders = clean_orders()
    customers = clean_customers()

    upsert_knot_status(orders)
    upsert_anchors(orders, customers)
    build_attributes_order_amount(orders)
    build_attributes_order_status(orders)
    build_customer_city(customers)
    build_ties(orders)

if __name__ == "__main__":
    main()