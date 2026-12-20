"""Storage layer (SQLite, stdlib). Swap for DuckDB/Postgres later if you like."""
import sqlite3

SCHEMA = """
-- TODO: design the tables. Every table needs tenant_id.
-- raw/clean per source, e.g.:
--   identity_users(tenant_id, user_id, email, status, mfa_enabled, updated_at, PRIMARY KEY (tenant_id, user_id))
--   cloud_accounts(...)
--   hr_employees(...)
-- plus:
--   quarantine(tenant_id, source, raw, reason, loaded_at)
--   ingest_runs(run_id, tenant_id, source, started_at, rows_read, rows_loaded, rows_updated, rows_quarantined)
"""


def connect(path: str = "platform.db") -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def upsert_if_newer(conn, table: str, record: dict, key_cols: list[str]) -> str:
    """Insert, or update ONLY if record['updated_at'] is newer than the stored one.
    Return 'inserted' | 'updated' | 'skipped_stale'.
    Hint: INSERT ... ON CONFLICT(...) DO UPDATE ... WHERE excluded.updated_at > table.updated_at
    """
    # TODO
    raise NotImplementedError
