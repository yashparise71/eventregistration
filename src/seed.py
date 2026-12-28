"""Load fictional seed data from data/seed.json into a SQLite database.

Usage:
    python -m src.seed                         # add missing fictional records (non-destructive)
    python -m src.seed --reset                 # ask confirmation, clear ONLY target DB, reload seed
    python -m src.seed --reset --yes --db ...  # non-interactive reset of specified DB
"""

import argparse
import json
import os
import sys

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.services import Services
from src.repository import Repository

DEFAULT_SEED_FILE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "seed.json"
)


def load_seed_data(seed_path: str | None = None) -> dict:
    path = seed_path or DEFAULT_SEED_FILE
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def seed_database(db_path: str = "data/events.db", reset: bool = False, seed_path: str | None = None) -> dict:
    data = load_seed_data(seed_path)
    repo = Repository(db_path=db_path)
    if reset:
        repo.clear_all_data()
    svc = Services(repo)

    summary = {"events_created": 0, "registrations_added": 0, "checkins_added": 0, "skipped": 0}

    for ev in data.get("events", []):
        try:
            svc.create_event(ev["event_id"], ev["title"], int(ev["capacity"]))
            summary["events_created"] += 1
        except ValueError:
            summary["skipped"] += 1

    for reg in data.get("registrations", []):
        res = svc.register_participant(reg["event_id"], reg["participant_id"], reg["name"])
        if res["status"] == "confirmed":
            summary["registrations_added"] += 1
        else:
            summary["skipped"] += 1

    for ci in data.get("checkins", []):
        res = svc.check_in(ci["event_id"], ci["participant_id"])
        if res["status"] == "checked_in":
            summary["checkins_added"] += 1
        else:
            summary["skipped"] += 1

    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description="Seed fictional data into the Event SQLite database.")
    parser.add_argument("--db", default="data/events.db", help="Target SQLite DB path (default: data/events.db)")
    parser.add_argument("--seed-file", default=None, help="Path to seed JSON (default: data/seed.json)")
    parser.add_argument("--reset", action="store_true", help="Clear existing records in target DB before seeding")
    parser.add_argument("--yes", action="store_true", help="Skip interactive reset confirmation")
    args = parser.parse_args(argv)

    if args.reset:
        print(f"WARNING: This affects only the database file: {os.path.abspath(args.db)}")
        print("All existing events, participants, registrations and check-ins in that file will be replaced by fictional seed data.")
        if not args.yes:
            try:
                answer = input("Type 'yes' to continue: ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                answer = ""
            if answer not in ("yes", "y"):
                print("Reset cancelled; database unchanged.")
                return 1

    summary = seed_database(db_path=args.db, reset=args.reset, seed_path=args.seed_file)
    print(f"Seed complete for {args.db}: {summary}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
