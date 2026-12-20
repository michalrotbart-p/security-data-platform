"""CLI: python main.py ingest --tenant acme   |   python main.py backfill ...   |   python main.py report"""
import argparse


def main() -> None:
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
    # TODO: connect(), then dispatch: ingest all sources for the tenant, print RunStats per source
    print(args)


if __name__ == "__main__":
    main()
