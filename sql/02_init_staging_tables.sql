-- сырое всё текстом
CREATE TABLE IF NOT EXISTS staging.orders_raw (
    order_id     TEXT,
    customer_id  TEXT,
    product_id   TEXT,
    order_date   TEXT,
    quantity      TEXT,
    amount       TEXT,
    order_status TEXT,
    city         TEXT,
    loaded_at    TIMESTAMP DEFAULT now()
);

-- отбракованные строки
CREATE TABLE IF NOT EXISTS staging.rejected (
    order_id    TEXT,
    reason      TEXT,
    raw_row     TEXT,
    rejected_at TIMESTAMP DEFAULT now()
);

-- клиенты
CREATE TABLE IF NOT EXISTS staging.customers_raw (
    customer_id TEXT,
    city        TEXT,
    loaded_at   TIMESTAMP DEFAULT now()
);