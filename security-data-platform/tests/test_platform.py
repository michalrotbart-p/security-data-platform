"""Contract, ingestion, idempotency, quarantine, and tenant isolation tests."""
import json

import pytest

from secplat.contracts import ContractError, normalize_email, parse_ts, to_bool
from secplat.db import connect, upsert_if_newer
from secplat.ingest import backfill, ingest
from secplat.tenancy import TenantScopedDB


def test_normalize_email_cleans_case_and_spaces():
    """Verify that email normalization trims and lowercases input."""
    assert normalize_email("  Dana.Cohen@ACME.com ") == "dana.cohen@acme.com"


def test_normalize_email_rejects_garbage():
    """Verify that malformed email values raise ContractError."""
    with pytest.raises(ContractError):
        normalize_email("not-an-email")


@pytest.mark.parametrize("value,expected", [
    (True, True), ("true", True), ("TRUE", True), ("1", True),
    (False, False), ("no", False), ("0", False),
    (None, None), ("", None),
])
def test_to_bool(value, expected):
    """Verify common boolean representations and unknown values."""
    assert to_bool(value) is expected


def test_parse_ts_supported_formats():
    """Verify timestamps are normalized and missing values become None."""
    assert parse_ts("2026-11-01T08:00:00Z") == "2026-11-01T08:00:00Z"
    assert parse_ts("2026-11-18") == "2026-11-18"
    assert parse_ts("never") is None


def test_ingesting_same_file_twice_is_idempotent(tmp_path):
    """Verify a repeated ingestion leaves the stored row count unchanged."""
    db_path = tmp_path / "platform.db"
    conn = connect(str(db_path))
    path = tmp_path / "identity.jsonl"
    path.write_text(
        json.dumps({
            "user_id": "U1",
            "email": "  Dana.Cohen@ACME.com ",
            "status": "ACTIVE",
            "mfa_enabled": "true",
            "updated_at": "2026-11-01T08:00:00Z",
        }) + "\n",
        encoding="utf-8",
    )

    ingest(conn, "acme", "identity", str(path))
    ingest(conn, "acme", "identity", str(path))

    assert conn.execute("SELECT COUNT(*) FROM identity_users").fetchone()[0] == 1
    conn.close()


def test_stale_identity_record_does_not_overwrite_newer_record():
    """Verify that an older updated_at cannot replace a newer identity row."""
    conn = connect(":memory:")
    newer = {
        "tenant_id": "acme",
        "user_id": "U1",
        "email": "dana@acme.com",
        "status": "ACTIVE",
        "mfa_enabled": True,
        "updated_at": "2026-11-20T08:00:00Z",
    }
    stale = dict(newer, status="SUSPENDED", updated_at="2026-10-01T08:00:00Z")

    assert upsert_if_newer(conn, "identity_users", newer, ["user_id"]) == "inserted"
    assert upsert_if_newer(conn, "identity_users", stale, ["user_id"]) == "skipped_stale"

    row = conn.execute(
        "SELECT status, updated_at FROM identity_users WHERE tenant_id = ?",
        ("acme",),
    ).fetchone()
    assert row["status"] == "ACTIVE"
    assert row["updated_at"] == "2026-11-20T08:00:00Z"


def test_bad_identity_record_is_quarantined(tmp_path):
    """Verify malformed or invalid source records enter quarantine with a reason."""
    conn = connect(":memory:")
    path = tmp_path / "identity.jsonl"
    path.write_text(
        "{broken json\n"
        + json.dumps({"email": "missing-user-id@acme.com"}) + "\n",
        encoding="utf-8",
    )

    stats = ingest(conn, "acme", "identity", str(path), max_quarantine_pct=100.0)

    assert stats.rows_read == 2
    assert stats.rows_quarantined == 2
    assert conn.execute(
        "SELECT COUNT(*) FROM quarantine WHERE tenant_id = 'acme'"
    ).fetchone()[0] == 2
    assert conn.execute(
        "SELECT reason FROM quarantine LIMIT 1"
    ).fetchone()["reason"]


def test_tenant_scoped_db_never_returns_another_tenant():
    """Verify tenant-scoped queries cannot read rows belonging to another tenant."""
    conn = connect(":memory:")
    conn.execute(
        """
        INSERT INTO identity_users
        (tenant_id, user_id, email, status, mfa_enabled, updated_at)
        VALUES ('acme', 'U1', 'a@acme.com', 'ACTIVE', 1, '2026-11-01T08:00:00Z'),
               ('globex', 'U2', 'b@globex.com', 'ACTIVE', 1, '2026-11-01T08:00:00Z')
        """
    )

    scoped = TenantScopedDB(conn, "acme")
    rows = scoped.query(
        "SELECT * FROM identity_users WHERE tenant_id = :tenant_id",
        {},
    )

    assert len(rows) == 1
    assert rows[0]["tenant_id"] == "acme"
    with pytest.raises(ValueError):
        scoped.query("SELECT * FROM identity_users")


def test_backfill_is_repeatable(tmp_path):
    """Verify reprocessing the same backfill does not change stored row counts."""
    conn = connect(":memory:")
    path = tmp_path / "identity_update.jsonl"
    path.write_text(
        json.dumps({
            "user_id": "U1",
            "email": "dana@acme.com",
            "status": "ACTIVE",
            "mfa_enabled": True,
            "updated_at": "2026-11-20T08:00:00Z",
        }) + "\n",
        encoding="utf-8",
    )

    backfill(
        conn, "acme", "identity", [str(path)],
        "2026-11-01", "2026-11-30",
    )
    backfill(
        conn, "acme", "identity", [str(path)],
        "2026-11-01", "2026-11-30",
    )

    assert conn.execute(
        "SELECT COUNT(*) FROM identity_users WHERE tenant_id = 'acme'"
    ).fetchone()[0] == 1
