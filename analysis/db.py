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


def save(df: pd.DataFrame, filename: str) -> None:
    """Write a result table to data/<filename> for the dashboard."""
    DATA.mkdir(exist_ok=True)
    df.to_csv(DATA / filename, index=False)
    print(f"  -> wrote data/{filename} ({len(df)} rows)")


MISMATCHES: list[str] = []


def check(label: str, got: float, target: float, tol: float) -> None:
    """Compare a result with the verified target from the project brief."""
    ok = abs(got - target) <= tol
    print(f"  [{'OK ' if ok else 'MISMATCH'}] {label}: got {got:,.4f}, target {target:,.4f} (tol {tol})")
    if not ok:
        MISMATCHES.append(label)


def finish() -> None:
    """Exit with an error if any check failed, so nothing silently drifts."""
    if MISMATCHES:
        raise SystemExit(f"STOP: {len(MISMATCHES)} result(s) do not match targets: {MISMATCHES}")
    print("All checks match the verified targets.")
