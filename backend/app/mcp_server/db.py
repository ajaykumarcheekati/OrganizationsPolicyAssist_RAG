import os
import psycopg
from psycopg.rows import dict_row

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://postgres:your_password@localhost:5432/postgres",
)

def get_connection():
    # dict_row returns rows as Python dicts instead of tuples
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)