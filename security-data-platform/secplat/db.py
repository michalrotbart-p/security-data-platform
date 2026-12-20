"""Storage layer (SQLite, stdlib). Swap for DuckDB/Postgres later if you like."""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS identity_users (
    tenant_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    email TEXT NOT NULL,
    status TEXT,
    mfa_enabled INTEGER,
    updated_at TEXT,
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE IF NOT EXISTS cloud_accounts (
    tenant_id TEXT NOT NULL,
    account_id TEXT NOT NULL,
    owner_email TEXT NOT NULL,
    role TEXT,
    is_admin INTEGER,
    last_login TEXT,
    PRIMARY KEY (tenant_id, account_id)
);

CREATE TABLE IF NOT EXISTS hr_employees (
    tenant_id TEXT NOT NULL,
    employee_id TEXT NOT NULL,
    email TEXT NOT NULL,
    department TEXT,
    employment_status TEXT,
    termination_date TEXT,
    PRIMARY KEY (tenant_id, employee_id)
);

CREATE TABLE IF NOT EXISTS quarantine (
    tenant_id TEXT NOT NULL,
    source TEXT NOT NULL,
    raw TEXT NOT NULL,
    reason TEXT NOT NULL,
    loaded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, source, raw, reason)
);

CREATE TABLE IF NOT EXISTS ingest_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id TEXT NOT NULL,
    source TEXT NOT NULL,
    started_at TEXT NOT NULL,
    duration_ms REAL NOT NULL,
    rows_read INTEGER NOT NULL,
    rows_loaded INTEGER NOT NULL,
    rows_updated INTEGER NOT NULL,
    rows_skipped_stale INTEGER NOT NULL,
    rows_quarantined INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_identity_tenant_email ON identity_users(tenant_id, email);
CREATE INDEX IF NOT EXISTS idx_cloud_tenant_email ON cloud_accounts(tenant_id, owner_email);
CREATE INDEX IF NOT EXISTS idx_hr_tenant_email ON hr_employees(tenant_id, email);
"""


def connect(path: str = "platform.db") -> sqlite3.Connection:
    """Create or open a SQLite database and initialize every tenant-aware table."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def upsert_if_newer(conn, table: str, record: dict, key_cols: list[str]) -> str:
    """Insert, or update ONLY if record['updated_at'] is newer than the stored one.
    Return 'inserted' | 'updated' | 'skipped_stale'.
    Hint: INSERT ... ON CONFLICT(...) DO UPDATE ... WHERE excluded.updated_at > table.updated_at
    """
    allowed_tables = {"identity_users", "cloud_accounts", "hr_employees"}
    if table not in allowed_tables:
        raise ValueError(f"unsupported table: {table}")
    if "tenant_id" not in record:
        raise ValueError("record must contain tenant_id")

    conflict_cols = list(dict.fromkeys(["tenant_id", *key_cols]))
    columns = [row[1] for row in conn.execute(f'PRAGMA table_info("{table}")')]
    unknown = [column for column in record if column not in columns]
    if unknown:
        raise ValueError(f"unknown columns for {table}: {', '.join(unknown)}")

    for column in conflict_cols:
        if column not in record:
            raise ValueError(f"missing key column: {column}")

    placeholders = ", ".join("?" for _ in conflict_cols)
    conflict_clause = ", ".join(conflict_cols)
    existing = conn.execute(
        f'SELECT * FROM "{table}" WHERE ' +
        " AND ".join(f'"{column}" = ?' for column in conflict_cols),
        [record[column] for column in conflict_cols],
    ).fetchone()

    data_columns = [column for column in columns if column in record]
    values = [record[column] for column in data_columns]
    insert_sql = (
        f'INSERT INTO "{table}" (' + ", ".join(data_columns) +
        ") VALUES (" + ", ".join("?" for _ in data_columns) + ")"
    )

    if existing is None:
        conn.execute(insert_sql, values)
        return "inserted"

    if "updated_at" in columns:
        incoming = record.get("updated_at")
        stored = existing["updated_at"]
        if incoming is not None and (stored is None or incoming > stored):
            update_columns = [column for column in data_columns if column not in conflict_cols]
            conn.execute(
                f'UPDATE "{table}" SET ' +
                ", ".join(f'"{column}" = ?' for column in update_columns) +
                " WHERE " +
                " AND ".join(f'"{column}" = ?' for column in conflict_cols),
                [record[column] for column in update_columns]
                + [record[column] for column in conflict_cols],
            )
            return "updated"
        return "skipped_stale"

    changed = any(existing[column] != record[column] for column in data_columns)
    if not changed:
        return "skipped_stale"

    update_columns = [column for column in data_columns if column not in conflict_cols]
    conn.execute(
        f'UPDATE "{table}" SET ' +
        ", ".join(f'"{column}" = ?' for column in update_columns) +
        " WHERE " +
        " AND ".join(f'"{column}" = ?' for column in conflict_cols),
        [record[column] for column in update_columns]
        + [record[column] for column in conflict_cols],
    )
    return "updated"
