"""Data contracts: what a valid record looks like per source.

A contract = required fields + a coercion/validation function per field.
Validation returns a cleaned record, or raises ContractError with a reason
(the reason is stored in the quarantine table).
"""
from dataclasses import dataclass
from typing import Any, Callable


class ContractError(ValueError):
    """Raised when a source record does not satisfy its data contract."""
    pass


@dataclass
class Contract:
    source: str
    key: str                              # primary key field name
    required: list[str]
    coercers: dict[str, Callable[[Any], Any]]

    def validate(self, record: dict) -> dict:
        """Return a cleaned record. Raise ContractError(reason) if invalid.

        - every field in `required` must be present and non-empty
        - apply coercers (e.g. normalize_email, to_bool, parse_ts)
        """
        if not isinstance(record, dict):
            raise ContractError("record is not an object")

        if "__error__" in record:
            raise ContractError(str(record["__error__"]))

        cleaned = dict(record)
        for field in self.required:
            if field not in record or record[field] is None:
                raise ContractError(f"missing required field: {field}")
            if isinstance(record[field], str) and not record[field].strip():
                raise ContractError(f"missing required field: {field}")

        if self.key not in cleaned:
            raise ContractError(f"missing required field: {self.key}")

        for field, coercer in self.coercers.items():
            if field in cleaned:
                try:
                    cleaned[field] = coercer(cleaned[field])
                except ContractError as exc:
                    raise ContractError(f"{field}: {exc}") from exc
            elif field in self.required:
                raise ContractError(f"missing required field: {field}")

        return cleaned


def normalize_email(value) -> str:
    """strip + lowercase; raise ContractError if it doesn't look like an email."""
    if value is None:
        raise ContractError("invalid email")
    normalized = str(value).strip().lower()
    if (
        len(normalized) > 254
        or normalized.count("@") != 1
        or any(part == "" for part in normalized.split("@"))
        or "." not in normalized.rsplit("@", 1)[1]
    ):
        raise ContractError("invalid email")
    return normalized


def to_bool(value) -> bool | None:
    """True/'true'/'TRUE'/'1'/'yes' -> True; False/'false'/'0'/'no' -> False;
    None/'' -> None (unknown). Anything else -> ContractError."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized == "":
            return None
        if normalized in {"true", "1", "yes"}:
            return True
        if normalized in {"false", "0", "no"}:
            return False
    raise ContractError("invalid boolean")


def parse_ts(value):
    """Parse the timestamp formats you see in the data into an ISO string.
    None/''/'never' -> None."""
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() == "never":
        return None

    from datetime import datetime

    candidates = (
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S%z",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d",
    )
    for fmt in candidates:
        try:
            parsed = datetime.strptime(text, fmt)
            if fmt == "%Y-%m-%d":
                return parsed.strftime("%Y-%m-%d")
            if fmt == "%Y-%m-%dT%H:%M:%SZ":
                return parsed.strftime("%Y-%m-%dT%H:%M:%SZ")
            if parsed.tzinfo is not None:
                return parsed.isoformat().replace("+00:00", "Z")
            return parsed.strftime("%Y-%m-%dT%H:%M:%S")
        except ValueError:
            continue
    raise ContractError("invalid timestamp")
