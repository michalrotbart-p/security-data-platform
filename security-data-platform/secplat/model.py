"""Entity model: person -> identity account -> cloud account -> role.

Create views (or tables) on top of the clean source tables.
Join key across sources: normalized email, always within the same tenant.
"""

MODEL_SQL = """
DROP VIEW IF EXISTS person_accounts;
DROP VIEW IF EXISTS person;

CREATE VIEW person AS
SELECT tenant_id, email
FROM hr_employees
UNION
SELECT tenant_id, email
FROM identity_users
UNION
SELECT tenant_id, owner_email AS email
FROM cloud_accounts;

CREATE VIEW person_accounts AS
SELECT
    p.tenant_id,
    p.email,
    hr.employee_id,
    hr.department,
    hr.employment_status,
    hr.termination_date,
    i.user_id,
    i.status AS identity_status,
    i.mfa_enabled,
    i.updated_at AS identity_updated_at,
    c.account_id,
    c.role,
    c.is_admin,
    c.last_login
FROM person AS p
LEFT JOIN hr_employees AS hr
    ON hr.tenant_id = p.tenant_id AND hr.email = p.email
LEFT JOIN identity_users AS i
    ON i.tenant_id = p.tenant_id AND i.email = p.email
LEFT JOIN cloud_accounts AS c
    ON c.tenant_id = p.tenant_id AND c.owner_email = p.email;
"""


def build_model(conn) -> None:
    """Create the reusable person and person-account entity views."""
    conn.executescript(MODEL_SQL)
