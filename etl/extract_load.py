import pandas as pd
from etl.db import engine

def load_orders(csv_path: str = "data/raw/orders.csv") -> int:
    df = pd.read_csv(csv_path, dtype=str)
    
    df.to_sql("orders_raw", engine, schema="staging",
                if_exists="append", index=False)
        
    return len(df)

def load_customers(csv_path: str = "data/raw/customers.csv") -> int:
    df = pd.read_csv(csv_path, dtype=str)
    
    df.to_sql("customers_raw", engine, schema="staging",
                if_exists="append", index=False)
        
    return len(df)

if __name__ == "__main__":
    print("orders", load_orders())
    print("customers", load_customers())