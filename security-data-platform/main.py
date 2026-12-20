"""CLI: python main.py ingest --tenant acme   |   python main.py backfill ...   |   python main.py report"""
import argparse
import os

from secplat.db import connect
from secplat.ingest import backfill, ingest
from secplat.model import build_model


def main() -> None:
    """Parse CLI arguments and run ingestion, backfill, or report commands."""
    parser = argparse.ArgumentParser(description="Mini security data platform")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ingest = sub.add_parser("ingest")
    p_ingest.add_argument("--tenant", required=True)

    p_back = sub.add_parser("backfill")
    p_back.add_argument("--tenant", required=True)
    p_back.add_argument("--from", dest="date_from", required=True)
    p_back.add_argument("--to", dest="date_to", required=True)

    sub.add_parser("report")

    args = parser.parse_args()
    conn = connect(os.environ.get("SECPLAT_DB", "platform.db"))
    build_model(conn)

    if args.cmd == "ingest":
        paths = {
            "identity": "identity.jsonl",
            "cloud": "cloud.csv",
            "hr": "hr.csv",
        }
        for source, filename in paths.items():
            path = os.path.join("data", args.tenant, filename)
            stats = ingest(conn, args.tenant, source, path)
            print(
                f"{stats.source}: read={stats.rows_read} loaded={stats.rows_loaded} "
                f"updated={stats.rows_updated} stale={stats.rows_skipped_stale} "
                f"quarantined={stats.rows_quarantined} "
                f"quarantine_pct={stats.quarantine_pct:.2f}"
            )

        update_path = os.path.join("data", args.tenant, "identity_update.jsonl")
        if os.path.exists(update_path):
            stats = ingest(conn, args.tenant, "identity", update_path)
            print(
                f"{stats.source}-update: read={stats.rows_read} loaded={stats.rows_loaded} "
                f"updated={stats.rows_updated} stale={stats.rows_skipped_stale} "
                f"quarantined={stats.rows_quarantined} "
                f"quarantine_pct={stats.quarantine_pct:.2f}"
            )

    elif args.cmd == "backfill":
        for source in ("identity", "cloud", "hr"):
            paths = []
            tenant_dir = os.path.join("data", args.tenant)
            if source == "identity":
                paths = [
                    os.path.join(tenant_dir, "identity.jsonl"),
                    os.path.join(tenant_dir, "identity_update.jsonl"),
                ]
            else:
                paths = [os.path.join(tenant_dir, f"{source}.csv")]
            stats_list = backfill(
                conn,
                args.tenant,
                source,
                [path for path in paths if os.path.exists(path)],
                args.date_from,
                args.date_to,
            )
            for stats in stats_list:
                print(
                    f"{stats.source}: read={stats.rows_read} loaded={stats.rows_loaded} "
                    f"updated={stats.rows_updated} stale={stats.rows_skipped_stale} "
                    f"quarantined={stats.rows_quarantined}"
                )

    else:
        rows = conn.execute(
            """
            SELECT tenant_id, source, COUNT(*) AS run_count,
                   SUM(rows_read) AS rows_read,
                   SUM(rows_loaded) AS rows_loaded,
                   SUM(rows_updated) AS rows_updated,
                   SUM(rows_quarantined) AS rows_quarantined
            FROM ingest_runs
            GROUP BY tenant_id, source
            ORDER BY tenant_id, source
            """
        ).fetchall()
        for row in rows:
            print(
                f"{row['tenant_id']} {row['source']}: runs={row['run_count']} "
                f"read={row['rows_read']} loaded={row['rows_loaded']} "
                f"updated={row['rows_updated']} quarantined={row['rows_quarantined']}"
            )

    conn.close()


if __name__ == "__main__":
    main()
