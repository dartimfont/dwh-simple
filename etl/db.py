import os
from sqlalchemy import create_engine

engine = create_engine(
    os.getenv("POSTGRES_URL"),
    pool_size=10,
    max_overflow=20,
    pool_timeout=30,
    pool_recycle=1800,
    pool_pre_ping=True
)