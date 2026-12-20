"""Tenant isolation helpers."""


class TenantScopedDB:
    """Wraps a connection so every query is forced to a single tenant.

    Design question: how do you make it hard to forget the tenant filter?
    (e.g. only expose query(sql, params) where sql must contain ':tenant_id',
    or run queries against per-tenant views / temp views filtered by tenant.)
    """

    def __init__(self, conn, tenant_id: str):
        self.conn = conn
        self.tenant_id = tenant_id

    def query(self, sql: str, params: dict | None = None) -> list[dict]:
        # TODO: reject SQL that doesn't reference tenant scoping; bind tenant_id automatically
        raise NotImplementedError
