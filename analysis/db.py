"""Shared helper: run a saved .sql file from queries/ against rideshare.db (read-only)."""
from pathlib import Path
import sqlite3

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "rideshare.db"
QUERIES = ROOT / "queries"
DATA = ROOT / "data"


def run_query(filename: str) -> pd.DataFrame:
    """Load queries/<filename> and return the result as a DataFrame."""
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Put rideshare.db in the project root: {DB_PATH}")
    sql = (QUERIES / filename).read_text(encoding="utf-8")
    # mode=ro opens the database read-only, so no script can change it.
    con = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    try:
        return pd.read_sql_query(sql, con)
    finally:
        con.close()
