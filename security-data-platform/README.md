# Mini security data platform

Practice project: a small, reusable ingestion framework + unified entity model for multi-tenant
security data (identity, cloud, HR).

## Run

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python make_data.py          # creates data/<tenant>/{identity.jsonl,identity_update.jsonl,cloud.csv,hr.csv}
python main.py ingest --tenant acme
pytest
```

## The task

Three tenants (acme, globex, initech) send exports from three systems:
- **identity** (JSONL): `user_id, email, status, mfa_enabled, updated_at`
- **cloud** (CSV): `account_id, owner_email, role, is_admin, last_login`
- **hr** (CSV): `employee_id, email, department, employment_status, termination_date`

The data is messy on purpose: email casing and spaces, duplicates, broken JSON, missing keys, bad types,
people present in some sources but not others, and a second identity export with newer AND stale records.

1. **Framework** (`secplat/connectors.py`, `contracts.py`): connector interface + data contracts.
   Invalid records go to a **quarantine table with a reason**, never silently dropped.
2. **Idempotency & backfills** (`db.py`, `ingest.py`): re-running a file changes nothing; newer `updated_at` wins;
   a late/older record never overwrites newer data; `backfill --from --to` is safe to repeat.
3. **Multi-tenancy** (`tenancy.py`): every row has `tenant_id`; tenant A can never read tenant B. Prove it with a test.
4. **Entity model** (`model.py`): `person` resolved across sources by normalized email;
   person -> identity account -> cloud account -> role.
5. **SQL questions** (`sql/questions.sql`): terminated-but-active, admins without MFA, orphaned cloud accounts,
   quarantine % per source, admin ownership / blast radius (Q5), ghost / non-human accounts (Q6).
6. **Reliability**: run summary per source (read/loaded/updated/quarantined/duration), fail loudly above a
   quarantine threshold, tests for contracts / idempotency / late data / tenant isolation.
7. **Discussion** (below).

Optional AI part: use an LLM (stub it, with validation + retries + fallback) to fuzzy-match people whose emails
differ, or to flag suspicious accounts.

## Suggested order

1. `contracts.py` helpers (`normalize_email`, `to_bool`, `parse_ts`) -- tests are already waiting
2. `Contract.validate`
3. Connectors' `extract`
4. Schema in `db.py` + `upsert_if_newer`
5. `ingest`
6. Tenant isolation
7. Model views + SQL questions
8. Backfill, CLI, README

## Design decisions
_(fill in as you go)_

## Discussion
- How does this change at 1B events/day? (Spark, partitioning, file formats, ClickHouse)
- Orchestration (Dagster/Airflow): what runs when, what do you monitor and alert on?
- Backups, recovery, access control, and per-customer isolation in production?

## Limitations / what I'd do next
_(fill in)_
