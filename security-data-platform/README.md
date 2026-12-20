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
- Emails are trimmed and lowercased before storage and joins.
- Unknown/missing booleans are stored as SQL `NULL`; `true/1/yes` and `false/0/no` are normalized.
- Timestamps are parsed into ISO or date strings. Identity updates are ordered by `updated_at`; equal and older timestamps do not replace newer data.
- Cloud and HR tables use exact-key plus field comparison because their exports do not provide a general update timestamp.
- Backfills filter identity `updated_at`, cloud `last_login`, and HR `termination_date` by inclusive ISO date bounds. Missing dates are skipped.
- `mfa_enabled = NULL` is treated as unknown and included with disabled MFA in the admin risk query.
- Admin blast-radius scoring: no HR owner = 4 points, terminated HR status = 2, and MFA disabled/unknown = 1. Higher scores are shown first.
- Ghost accounts are tenants with no HR owner and no login in the current 90-day window. Missing and `never` logins are treated as inactive/unknown.
- Quarantine is deduplicated by tenant, source, raw payload, and reason.

## Discussion
- At 1B events/day, use immutable object storage for raw exports, partitioned columnar files (Parquet), and distributed processing (Spark). Keep tenant and event-date partitions, maintain incremental merge keys, and serve latest state with ClickHouse/Postgres. Separate hot ingestion and bulk backfill workloads.
- Orchestrate by tenant and source dependencies: validate exports, ingest identity/HR/cloud, refresh entity views, run SQL checks, and publish run results. Monitor read/load/update/quarantine counts, quarantine percentage, latency, freshness, and repeated failures; alert on threshold breaches or stale source exports.
- Production needs encrypted backups, point-in-time recovery, least-privilege identities, tenant-scoped credentials and policies, immutable audit logs, secrets rotation, network isolation, and tested restoration procedures. For the strongest isolation, separate databases or schemas and never rely only on application filters.

## Limitations / what I'd do next
- SQLite is sufficient for this exercise but not concurrent multi-process ingestion or warehouse-scale analytics.
- The next step would add atomic bulk upserts, source-level file event IDs, resumable checkpoints, dead-letter replay, metrics export, and schema migrations.
- The optional fuzzy person matching and LLM-based suspicious-account scoring are not implemented.
