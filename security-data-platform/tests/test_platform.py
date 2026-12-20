"""Starter tests. Add more as you build (idempotency, late data, tenant isolation, quarantine)."""
import pytest

from secplat.contracts import ContractError, normalize_email, to_bool


def test_normalize_email_cleans_case_and_spaces():
    assert normalize_email("  Dana.Cohen@ACME.com ") == "dana.cohen@acme.com"


def test_normalize_email_rejects_garbage():
    with pytest.raises(ContractError):
        normalize_email("not-an-email")


@pytest.mark.parametrize("value,expected", [
    (True, True), ("true", True), ("TRUE", True), ("1", True),
    (False, False), ("no", False), ("0", False),
    (None, None), ("", None),
])
def test_to_bool(value, expected):
    assert to_bool(value) is expected


# TODO tests to write yourself:
# - ingesting the same file twice leaves row counts unchanged (idempotency)
# - a stale (older updated_at) record does not overwrite a newer one
# - bad records land in quarantine with a reason
# - TenantScopedDB for tenant A never returns tenant B rows
