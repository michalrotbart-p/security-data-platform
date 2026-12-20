-- Write each query so it runs per tenant (use :tenant_id).

-- Q1: Terminated employees who still have an ACTIVE identity account or any cloud account
SELECT DISTINCT
    hr.tenant_id,
    hr.employee_id,
    hr.email,
    hr.department,
    i.user_id,
    i.status AS identity_status,
    c.account_id
FROM hr_employees AS hr
LEFT JOIN identity_users AS i
    ON i.tenant_id = hr.tenant_id
   AND i.email = hr.email
LEFT JOIN cloud_accounts AS c
    ON c.tenant_id = hr.tenant_id
   AND c.owner_email = hr.email
WHERE hr.tenant_id = :tenant_id
  AND LOWER(hr.employment_status) = 'terminated'
  AND (
      LOWER(i.status) = 'active'
      OR c.account_id IS NOT NULL
  );

-- Q2: Cloud admins whose identity account has MFA disabled (or unknown -- decide and document)
SELECT
    c.tenant_id,
    c.account_id,
    c.owner_email,
    i.user_id,
    i.mfa_enabled
FROM cloud_accounts AS c
LEFT JOIN identity_users AS i
    ON i.tenant_id = c.tenant_id
   AND i.email = c.owner_email
WHERE c.tenant_id = :tenant_id
  AND c.is_admin = 1
  AND (i.mfa_enabled IS NULL OR i.mfa_enabled = 0);

-- Q3: Cloud accounts whose owner_email matches no HR employee (orphans)
SELECT c.tenant_id, c.account_id, c.owner_email, c.role, c.is_admin, c.last_login
FROM cloud_accounts AS c
LEFT JOIN hr_employees AS hr
    ON hr.tenant_id = c.tenant_id
   AND hr.email = c.owner_email
WHERE c.tenant_id = :tenant_id
  AND hr.employee_id IS NULL;

-- Q4: Per tenant and source: percentage of records quarantined
WITH source_totals AS (
    SELECT tenant_id, source,
           SUM(rows_read) AS rows_read,
           SUM(rows_quarantined) AS rows_quarantined
    FROM ingest_runs
    WHERE tenant_id = :tenant_id
    GROUP BY tenant_id, source
)
SELECT tenant_id,
       source,
       rows_read,
       rows_quarantined,
       CASE WHEN rows_read = 0 THEN 0.0
            ELSE 100.0 * rows_quarantined / rows_read
       END AS quarantine_pct
FROM source_totals;

-- Q5 (ownership / blast radius): for every cloud ADMIN account, show owner, department,
-- employment status, identity status and MFA. Order the riskiest first
-- (terminated owner, MFA off, or no owner at all). Decide and document the ordering.
SELECT
    c.tenant_id,
    c.account_id,
    c.owner_email,
    hr.department,
    hr.employment_status,
    i.status AS identity_status,
    i.mfa_enabled,
    (
        CASE WHEN hr.employee_id IS NULL THEN 4 ELSE 0 END
      + CASE WHEN LOWER(COALESCE(hr.employment_status, '')) = 'terminated' THEN 2 ELSE 0 END
      + CASE WHEN i.mfa_enabled IS NULL OR i.mfa_enabled = 0 THEN 1 ELSE 0 END
    ) AS risk_score
FROM cloud_accounts AS c
LEFT JOIN hr_employees AS hr
    ON hr.tenant_id = c.tenant_id
   AND hr.email = c.owner_email
LEFT JOIN identity_users AS i
    ON i.tenant_id = c.tenant_id
   AND i.email = c.owner_email
WHERE c.tenant_id = :tenant_id
  AND c.is_admin = 1
ORDER BY risk_score DESC, c.account_id;

-- Q6 (non-human / ghost accounts): cloud accounts with no HR owner AND no login in the
-- last 90 days (or never logged in). Flag them as likely service/ghost accounts.
-- Document how you treat missing/'never' last_login.
SELECT
    c.tenant_id,
    c.account_id,
    c.owner_email,
    c.role,
    c.last_login
FROM cloud_accounts AS c
LEFT JOIN hr_employees AS hr
    ON hr.tenant_id = c.tenant_id
   AND hr.email = c.owner_email
WHERE c.tenant_id = :tenant_id
  AND hr.employee_id IS NULL
  AND (
      c.last_login IS NULL
      OR date(c.last_login) < date('now', '-90 days')
  );
