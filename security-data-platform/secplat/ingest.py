"""The ingestion runner: extract -> validate -> load / quarantine, with stats."""
from dataclasses import dataclass


@dataclass
class RunStats:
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
    # TODO
    raise NotImplementedError


def backfill(conn, tenant_id: str, source: str, paths: list[str], date_from: str, date_to: str) -> list[RunStats]:
    """Reprocess a date range safely (must be idempotent).
    Decide: how do you pick which records/files are in range? Document it in the README."""
    # TODO
    raise NotImplementedError
