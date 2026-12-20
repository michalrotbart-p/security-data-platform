"""Entity model: person -> identity account -> cloud account -> role.

Create views (or tables) on top of the clean source tables.
Join key across sources: normalized email, always within the same tenant.
"""

MODEL_SQL = """
-- TODO
-- CREATE VIEW person AS ...            (one row per tenant_id + normalized email, from HR/identity/cloud)
-- CREATE VIEW person_accounts AS ...   (person with their identity + cloud accounts and roles)
"""


def build_model(conn) -> None:
    conn.executescript(MODEL_SQL)
