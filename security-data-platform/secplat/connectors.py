"""Reusable connector interface. Adding a 4th source should be ~20 lines."""
from abc import ABC, abstractmethod
from collections.abc import Iterator
import csv
import json

from .contracts import Contract, normalize_email, to_bool, parse_ts


class Connector(ABC):
    source: str          # e.g. "identity"
    contract: Contract

    @abstractmethod
    def extract(self, path: str) -> Iterator[dict]:
        """Yield raw records from a file. Must NOT crash on one bad line:
        yield something the framework can quarantine (e.g. {'__raw__': line, '__error__': ...})."""

    def transform(self, record: dict) -> dict:
        """Optional hook: rename fields / derive columns after validation."""
        return record


class IdentityConnector(Connector):
    """Read line-delimited JSON identity exports and quarantine malformed lines."""

    source = "identity"
    contract = Contract(
        source="identity",
        key="user_id",
        required=["user_id", "email", "status", "updated_at"],
        coercers={
            "email": normalize_email,
            "mfa_enabled": to_bool,
            "updated_at": parse_ts,
        },
    )

    def extract(self, path: str) -> Iterator[dict]:
        with open(path, "r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                try:
                    record = json.loads(line)
                    if not isinstance(record, dict):
                        raise ValueError("JSON value is not an object")
                    yield record
                except (json.JSONDecodeError, ValueError) as exc:
                    yield {
                        "__raw__": line.rstrip("\n"),
                        "__error__": f"line {line_number}: invalid JSON: {exc}",
                    }


class CloudConnector(Connector):
    """Read cloud account CSV exports and expose each row as a raw record."""

    source = "cloud"
    contract = Contract(
        source="cloud",
        key="account_id",
        required=["account_id", "owner_email"],
        coercers={
            "owner_email": normalize_email,
            "is_admin": to_bool,
            "last_login": parse_ts,
        },
    )

    def extract(self, path: str) -> Iterator[dict]:
        with open(path, "r", encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                yield row


class HRConnector(Connector):
    """Read HR CSV exports and expose each row as a raw record."""

    source = "hr"
    contract = Contract(
        source="hr",
        key="employee_id",
        required=["employee_id", "email"],
        coercers={
            "email": normalize_email,
            "termination_date": parse_ts,
        },
    )

    def extract(self, path: str) -> Iterator[dict]:
        with open(path, "r", encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                yield row


CONNECTORS: dict[str, type[Connector]] = {
    "identity": IdentityConnector,
    "cloud": CloudConnector,
    "hr": HRConnector,
}
