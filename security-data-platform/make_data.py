"""Generate messy multi-tenant source exports under data/<tenant>/.

Per tenant:
  identity.jsonl         Okta-like users
  identity_update.jsonl  a later export: updated records + some LATE (older) records
  cloud.csv              AWS-IAM-like accounts
  hr.csv                 HR employees
"""
import csv
import json
import os
import random

random.seed(7)

TENANTS = ["acme", "globex", "initech"]
FIRST = ["dana", "omer", "noa", "yoni", "lior", "tamar", "ido", "maya", "eli", "shir"]
LAST = ["cohen", "levi", "mizrahi", "peretz", "katz", "azulay", "dayan", "bar"]


def mess_email(email: str) -> str:
    return random.choice([email, email.upper(), " " + email + " ", email.title()])


def make_tenant(tenant: str, n: int = 40) -> None:
    os.makedirs(f"data/{tenant}", exist_ok=True)
    people = []
    for i in range(n):
        first, last = random.choice(FIRST), random.choice(LAST)
        people.append({
            "n": i,
            "email": f"{first}.{last}{i}@{tenant}.com",
            "terminated": random.random() < 0.2,
        })

    # HR: most people, a few missing; some bad rows
    with open(f"data/{tenant}/hr.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["employee_id", "email", "department", "employment_status", "termination_date"])
        for p in people:
            if random.random() < 0.08:
                continue  # person not in HR
            w.writerow([
                f"E{p['n']:04d}",
                mess_email(p["email"]),
                random.choice(["eng", "sales", "it", "finance", ""]),
                "terminated" if p["terminated"] else "active",
                "2026-10-15" if p["terminated"] else "",
            ])
        w.writerow(["", "", "", "", ""])  # empty row
        w.writerow(["E9999", "not-an-email", "eng", "active", ""])  # bad email

    # Identity: most people, mfa mostly on; terminated people often still active (the bug to find)
    def identity_row(p, updated_at):
        return {
            "user_id": f"U{p['n']:04d}",
            "email": mess_email(p["email"]),
            "status": random.choice(["ACTIVE", "ACTIVE", "SUSPENDED"]) if p["terminated"] else "ACTIVE",
            "mfa_enabled": random.choice([True, True, True, False, "true", "no", None]),
            "updated_at": updated_at,
        }

    with open(f"data/{tenant}/identity.jsonl", "w") as f:
        for p in people:
            if random.random() < 0.05:
                continue
            f.write(json.dumps(identity_row(p, "2026-11-01T08:00:00Z")) + "\n")
        f.write("{broken json\n")
        f.write(json.dumps({"email": "no-user-id@x.com"}) + "\n")  # missing user_id

    # Second export: newer updates for some, STALE records (older updated_at) for others
    with open(f"data/{tenant}/identity_update.jsonl", "w") as f:
        for p in random.sample(people, 10):
            f.write(json.dumps(identity_row(p, "2026-11-20T08:00:00Z")) + "\n")  # newer
        for p in random.sample(people, 5):
            f.write(json.dumps(identity_row(p, "2026-10-01T08:00:00Z")) + "\n")  # late / stale

    # Cloud: owner_email sometimes unknown to HR (orphans); admins without MFA live elsewhere
    with open(f"data/{tenant}/cloud.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["account_id", "owner_email", "role", "is_admin", "last_login"])
        for p in people:
            if random.random() < 0.15:
                continue
            w.writerow([
                f"AWS-{tenant}-{p['n']:04d}",
                mess_email(p["email"]),
                random.choice(["developer", "readonly", "admin", "billing"]),
                random.choice(["true", "false", "TRUE", "1", "0", ""]),
                random.choice(["2026-11-10 09:00:00", "2026-11-18", "", "never"]),
            ])
        for k in range(3):  # orphan service/ghost accounts
            w.writerow([f"AWS-{tenant}-ghost{k}", f"ghost{k}@{tenant}.com", "admin", "true", "2026-09-01"])
        w.writerow(["AWS-dup", "dup@x.com", "admin", "true", "2026-09-01"])
        w.writerow(["AWS-dup", "dup@x.com", "admin", "true", "2026-09-01"])  # exact duplicate


for t in TENANTS:
    make_tenant(t)
print(f"Wrote data for {len(TENANTS)} tenants under data/")
