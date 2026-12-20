"""The ingestion runner: extract -> validate -> load / quarantine, with stats."""
from dataclasses import dataclass
import json
import time

from .connectors import CONNECTORS
from .contracts import ContractError
from .db import upsert_if_newer


@dataclass
class RunStats:
    """Summarize the rows and outcomes produced by one source ingestion."""

    tenant_id: str
    source: str
    rows_read: int = 0
    rows_loaded: int = 0
    rows_updated: int = 0
    rows_skipped_stale: int = 0
    rows_quarantined: int = 0

    @property
    def quarantine_pct(self) -> float:
        return 100 * self.rows_quarantined / self.rows_read if self.rows_read else 0.0


def ingest(conn, tenant_id: str, source: str, path: str, max_quarantine_pct: float = 30.0) -> RunStats:
    """Run one source file for one tenant.

    - look up the connector in CONNECTORS
    - for each raw record: validate with the contract; on ContractError -> quarantine with reason
    - valid records -> upsert_if_newer (idempotent: re-running changes nothing)
    - record an ingest_runs row
    - if quarantine_pct > max_quarantine_pct: raise (fail loudly) AFTER saving stats
    """
    if source not in CONNECTORS:
        raise ValueError(f"unknown source: {source}")

    connector = CONNECTORS[source]()
    stats = RunStats(tenant_id=tenant_id, source=source)
    started_at = time.time()
    started_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(started_at))

    table = {
        "identity": "identity_users",
        "cloud": "cloud_accounts",
        "hr": "hr_employees",
    }[source]
    key_columns = {
        "identity": ["user_id"],
        "cloud": ["account_id"],
        "hr": ["employee_id"],
    }[source]

    try:
        for raw_record in connector.extract(path):
            stats.rows_read += 1
            try:
                record = connector.contract.validate(raw_record)
                record["tenant_id"] = tenant_id
                outcome = upsert_if_newer(conn, table, record, key_columns)
                stats.rows_loaded += 1
                if outcome == "updated":
                    stats.rows_updated += 1
                elif outcome == "skipped_stale":
                    stats.rows_skipped_stale += 1
            except ContractError as exc:
                stats.rows_quarantined += 1
                raw = json.dumps(raw_record, sort_keys=True, ensure_ascii=False)
                conn.execute(
                    """
                    INSERT OR IGNORE INTO quarantine
                    (tenant_id, source, raw, reason)
                    VALUES (?, ?, ?, ?)
                    """,
                    (tenant_id, source, raw, str(exc)),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    duration_ms = (time.time() - started_at) * 1000
    conn.execute(
        """
        INSERT INTO ingest_runs (
            tenant_id, source, started_at, duration_ms, rows_read,
            rows_loaded, rows_updated, rows_skipped_stale, rows_quarantined
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            tenant_id,
            source,
            started_iso,
            duration_ms,
            stats.rows_read,
            stats.rows_loaded,
            stats.rows_updated,
            stats.rows_skipped_stale,
            stats.rows_quarantined,
        ),
    )
    conn.commit()

    if stats.quarantine_pct > max_quarantine_pct:
        raise RuntimeError(
            f"{source} quarantine rate {stats.quarantine_pct:.2f}% exceeds "
            f"threshold {max_quarantine_pct:.2f}%"
        )
    return stats


def backfill(conn, tenant_id: str, source: str, paths: list[str], date_from: str, date_to: str) -> list[RunStats]:
    """Reprocess a date range safely (must be idempotent).
    Decide: how do you pick which records/files are in range? Document it in the README."""
    if source not in CONNECTORS:
        raise ValueError(f"unknown source: {source}")

    if date_from > date_to:
        raise ValueError("date_from must be on or before date_to")

    connector = CONNECTORS[source]()
    stats: list[RunStats] = []
    date_field = {
        "identity": "updated_at",
        "cloud": "last_login",
        "hr": "termination_date",
    }[source]
    table = {
        "identity": "identity_users",
        "cloud": "cloud_accounts",
        "hr": "hr_employees",
    }[source]
    key_columns = {
        "identity": ["user_id"],
        "cloud": ["account_id"],
        "hr": ["employee_id"],
    }[source]

    started_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    for path in paths:
        run_started = time.time()
        run_stats = RunStats(tenant_id=tenant_id, source=source)
        for raw_record in connector.extract(path):
            run_stats.rows_read += 1
            try:
                record = connector.contract.validate(raw_record)
                date_value = record.get(date_field)
                if date_value is None:
                    continue
                date_part = str(date_value)[:10]
                if date_part < date_from or date_part > date_to:
                    continue
                record["tenant_id"] = tenant_id
                outcome = upsert_if_newer(conn, table, record, key_columns)
                run_stats.rows_loaded += 1
                if outcome == "updated":
                    run_stats.rows_updated += 1
                elif outcome == "skipped_stale":
                    run_stats.rows_skipped_stale += 1
            except ContractError as exc:
                run_stats.rows_quarantined += 1
                raw = json.dumps(raw_record, sort_keys=True, ensure_ascii=False)
                conn.execute(
                    "INSERT OR IGNORE INTO quarantine "
                    "(tenant_id, source, raw, reason) VALUES (?, ?, ?, ?)",
                    (tenant_id, source, raw, str(exc)),
                )

        conn.execute(
            """
            INSERT INTO ingest_runs (
                tenant_id, source, started_at, duration_ms, rows_read,
                rows_loaded, rows_updated, rows_skipped_stale, rows_quarantined
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                tenant_id,
                source,
                started_iso,
                (time.time() - run_started) * 1000,
                run_stats.rows_read,
                run_stats.rows_loaded,
                run_stats.rows_updated,
                run_stats.rows_skipped_stale,
                run_stats.rows_quarantined,
            ),
        )
        conn.commit()
        stats.append(run_stats)
    return stats
