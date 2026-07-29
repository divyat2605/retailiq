"""
Shared database connection helper for the ETL pipeline.
Reads connection details from environment variables (see .env.example),
with sane local-dev defaults so `docker compose up` + this script just works.
"""

import os
from sqlalchemy import create_engine

DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
DB_PORT = os.getenv("POSTGRES_PORT", "5432")
DB_NAME = os.getenv("POSTGRES_DB", "retailiq")
DB_USER = os.getenv("POSTGRES_USER", "postgres")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD", "retailiq_pw")


def get_engine():
    url = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    return create_engine(url)
