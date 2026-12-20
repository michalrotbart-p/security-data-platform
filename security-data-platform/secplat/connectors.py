"""Reusable connector interface. Adding a 4th source should be ~20 lines."""
from abc import ABC, abstractmethod
from collections.abc import Iterator

from .contracts import Contract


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
    # TODO: source = "identity", contract = Contract(...), extract() reads JSONL
    pass


class CloudConnector(Connector):
    # TODO: source = "cloud", extract() reads CSV
    pass


class HRConnector(Connector):
    # TODO: source = "hr", extract() reads CSV
    pass


CONNECTORS: dict[str, type[Connector]] = {
    "identity": IdentityConnector,
    "cloud": CloudConnector,
    "hr": HRConnector,
}
