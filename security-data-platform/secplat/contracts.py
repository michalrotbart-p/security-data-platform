"""Data contracts: what a valid record looks like per source.

A contract = required fields + a coercion/validation function per field.
Validation returns a cleaned record, or raises ContractError with a reason
(the reason is stored in the quarantine table).
"""
from dataclasses import dataclass
from typing import Any, Callable


class ContractError(ValueError):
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
        # TODO
        raise NotImplementedError


def normalize_email(value) -> str:
    """strip + lowercase; raise ContractError if it doesn't look like an email."""
    # TODO
    raise NotImplementedError


def to_bool(value) -> bool | None:
    """True/'true'/'TRUE'/'1'/'yes' -> True; False/'false'/'0'/'no' -> False;
    None/'' -> None (unknown). Anything else -> ContractError."""
    # TODO
    raise NotImplementedError


def parse_ts(value):
    """Parse the timestamp formats you see in the data into an ISO string.
    None/''/'never' -> None."""
    # TODO
    raise NotImplementedError
