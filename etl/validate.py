from sqlalchemy import text
from etl.db import engine

CHECKS = {
    "anchors_have_rows": """
        SELECT COUNT(*) FROM dwh.anchor_order
    """,
    "no_inverted_intervals": """
        SELECT COUNT(*) FROM dwh.attr_order_amount
        WHERE valid_to IS NOT NULL AND valid_from > valid_to
    """,
    "no_duplicate_open_amount": """
        SELECT COUNT(*) FROM (
            SELECT order_id FROM dwh.attr_order_amount
            WHERE valid_to IS NULL
            GROUP BY order_id
            HAVING COUNT(*) > 1
        ) t
    """,
    "no_duplicate_open_status": """
        SELECT COUNT(*) FROM (
            SELECT order_id FROM dwh.attr_order_status
            WHERE valid_to IS NULL
            GROUP BY order_id
            HAVING COUNT(*) > 1
        ) t
    """,
    "no_duplicate_open_tie": """
        SELECT COUNT(*) FROM (
            SELECT order_id FROM dwh.tie_order_customer
            WHERE valid_to IS NULL
            GROUP BY order_id
            HAVING COUNT(*) > 1
        ) t
    """
}



def run():
    errors = []
    with engine.connect() as conn:
        for name, sql in CHECKS.items():
            val = conn.execute(text(sql)).scalar()

            if name == "anchors_have_rows":
                ok = val and val > 0
            else:
                ok = (val == 0)

            if not ok:
                errors.append((name, val))
                
    if errors:
        raise AssertionError(f"validation failed: {errors}")
    print("all checkes passed")

if __name__ == "__main__":
    run()