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
        """Execute only tenant-scoped SQL and automatically bind the tenant ID."""
        normalized = " ".join(sql.lower().split())
        if ":tenant_id" not in normalized:
            raise ValueError("query must reference ':tenant_id'")

        bound_params = dict(params or {})
        if "tenant_id" in bound_params and bound_params["tenant_id"] != self.tenant_id:
            raise ValueError("caller cannot override tenant_id")
        bound_params["tenant_id"] = self.tenant_id

        try:
            cursor = self.conn.execute(sql, bound_params)
        except Exception:
            raise

        columns = [description[0] for description in cursor.description or []]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
