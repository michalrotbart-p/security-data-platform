-- Write each query so it runs per tenant (use :tenant_id).

-- Q1: Terminated employees who still have an ACTIVE identity account or any cloud account
-- TODO

-- Q2: Cloud admins whose identity account has MFA disabled (or unknown -- decide and document)
-- TODO

-- Q3: Cloud accounts whose owner_email matches no HR employee (orphans)
-- TODO

-- Q4: Per tenant and source: percentage of records quarantined
-- TODO

-- Q5 (ownership / blast radius): for every cloud ADMIN account, show owner, department,
-- employment status, identity status and MFA. Order the riskiest first
-- (terminated owner, MFA off, or no owner at all). Decide and document the ordering.
-- TODO

-- Q6 (non-human / ghost accounts): cloud accounts with no HR owner AND no login in the
-- last 90 days (or never logged in). Flag them as likely service/ghost accounts.
-- Document how you treat missing/'never' last_login.
-- TODO
