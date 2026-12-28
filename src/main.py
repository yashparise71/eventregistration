"""Terminal menu and user interaction for the Event Registration System."""

import logging
from logging.handlers import RotatingFileHandler
import os
import sys

if __package__ in (None, ""):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.services import Services

logger = logging.getLogger("event_app")


class _ExitApp(Exception):
    pass


def _setup_logging():
    try:
        os.makedirs("logs", exist_ok=True)
        log_path = os.path.join("logs", "app.log")
    except OSError:
        log_path = "app.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            RotatingFileHandler(log_path, maxBytes=1_000_000, backupCount=3, encoding="utf-8"),
        ],
    )


def _prompt(text: str) -> str:
    try:
        return input(text).strip()
    except (EOFError, KeyboardInterrupt):
        print()
        raise _ExitApp()


def _print_outcome(result: dict, ok_statuses=("ok", "confirmed", "checked_in", "cancelled")):
    status = result.get("status")
    if status in ok_statuses:
        print(result["message"])
    elif status == "error":
        print(f"Error: {result['message']}")
    else:
        print(f"Rejected: {result['message']}")


def _print_event_row(services: Services, event):
    details = services.get_event_details(event.event_id)
    avail = details["available_places"] if details["status"] == "ok" else max(event.capacity, 0)
    print(f"{event.event_id} - {event.title} | capacity {event.capacity} | available {avail} places")


def run_menu(services: Services):
    while True:
        print("\n--- Event Registration System ---")
        print("1. Create Event")
        print("2. Register Participant")
        print("3. Check In Participant")
        print("4. List Attendees")
        print("5. Available Places")
        print("6. Exit")
        print("7. Cancel Registration")
        print("8. Search Event")
        print("9. List All Events")
        print("10. Update Event")
        print("11. Delete Event")
        print("12. Attendance Summary")
        print("13. Export Attendees to CSV")
        print("14. Backup Database")
        print("15. Restore Database")
        choice = _prompt("Enter choice: ")

        try:
            if choice == "1":
                eid = _prompt("Enter event ID: ")
                title = _prompt("Enter event title: ")
                cap_str = _prompt("Enter capacity: ")
                try:
                    cap = int(cap_str)
                except ValueError:
                    print("Rejected: Capacity must be an integer.")
                    continue
                try:
                    event = services.create_event(eid, title, cap)
                    print(f"Event created; {event.capacity} places ({event.event_id} - {event.title})")
                    logger.info("Created event %s with capacity %s", event.event_id, event.capacity)
                except ValueError as ve:
                    print(f"Rejected: {ve}")
                    logger.warning("Event creation rejected: %s", ve)

            elif choice == "2":
                eid = _prompt("Enter event ID: ")
                pid = _prompt("Enter participant ID: ")
                pname = _prompt("Enter participant name: ")
                result = services.register_participant(eid, pid, pname)
                _print_outcome(result)
                logger.info("Register %s -> %s (%s)", pid, eid, result["status"])

            elif choice == "3":
                eid = _prompt("Enter event ID: ")
                pid = _prompt("Enter participant ID: ")
                result = services.check_in(eid, pid)
                _print_outcome(result)
                logger.info("Check-in %s -> %s (%s)", pid, eid, result["status"])

            elif choice == "4":
                eid = _prompt("Enter event ID: ")
                report = services.list_attendees(eid)
                if report["status"] == "error":
                    print(f"Error: {report['message']}")
                else:
                    print(f"\n--- Attendees for {report['title']} ({report['event_id']}) ---")
                    if not report["attendees"]:
                        print("  (no registered participants yet)")
                    checked_in = set(report["checked_in_ids"])
                    for a in report["attendees"]:
                        mark = "x" if a.participant_id in checked_in else " "
                        print(f"  [{mark}] {a.participant_id}: {a.name}")
                    print(
                        f"Registered: {report['registered_count']} | "
                        f"Attendance: {report['attendance_count']} / {report['capacity']} | "
                        f"Available places: {report['available_places']}"
                    )

            elif choice == "5":
                eid = _prompt("Enter event ID: ")
                avail = services.get_available_places(eid)
                if avail["status"] == "error":
                    print(f"Error: {avail['message']}")
                else:
                    print(
                        f"Available places for {avail['event_id']}: {avail['available_places']} "
                        f"(capacity {avail['capacity']}, registered {avail['registered_count']})"
                    )

            elif choice in ("6", "0"):
                print("Goodbye!")
                logger.info("Application exited by user")
                return

            elif choice == "7":
                eid = _prompt("Enter event ID: ")
                pid = _prompt("Enter participant ID to cancel: ")
                result = services.cancel_registration(eid, pid)
                _print_outcome(result)
                logger.info("Cancel %s -> %s (%s)", pid, eid, result["status"])

            elif choice == "8":
                keyword = _prompt("Enter event ID or title keyword to search: ")
                exact = services.get_event_details(keyword)
                if exact["status"] == "ok":
                    e = exact["event"]
                    print(f"Found event: {e.event_id} - {e.title}")
                    print(f"Capacity: {e.capacity}, Registered: {exact['registered_count']}, Available: {exact['available_places']} places")
                else:
                    matches = services.search_events(keyword)["events"]
                    if not matches:
                        print(f"Not found: no event matching '{keyword}'")
                    else:
                        print(f"Matching events ({len(matches)}):")
                        for e in matches:
                            _print_event_row(services, e)

            elif choice == "9":
                events = services.list_events()["events"]
                if not events:
                    print("No events found.")
                else:
                    print(f"--- All Events ({len(events)}) ---")
                    for e in events:
                        _print_event_row(services, e)

            elif choice == "10":
                eid = _prompt("Enter event ID to update: ")
                details = services.get_event_details(eid)
                if details["status"] == "error":
                    print(f"Error: {details['message']}")
                    continue
                current = details["event"]
                print(f"Current: {current.title} (capacity {current.capacity})")
                new_title = _prompt("Enter new title (press Enter to keep current): ")
                cap_str = _prompt("Enter new capacity (press Enter to keep current): ")
                new_cap = None
                if cap_str:
                    try:
                        new_cap = int(cap_str)
                    except ValueError:
                        print("Rejected: Capacity must be an integer.")
                        continue
                result = services.update_event(eid, title=new_title or None, capacity=new_cap)
                _print_outcome(result)

            elif choice == "11":
                eid = _prompt("Enter event ID to delete: ")
                result = services.delete_event(eid)
                _print_outcome(result)
                logger.info("Delete event %s (%s)", eid, result["status"])

            elif choice == "12":
                eid = _prompt("Enter event ID (press Enter for all events): ")
                summary = services.get_attendance_summary(eid or None)
                if summary["status"] == "error":
                    print(f"Error: {summary['message']}")
                elif eid:
                    print(f"--- Attendance Summary: {summary['title']} ({summary['event_id']}) ---")
                    print(f"Capacity: {summary['capacity']}")
                    print(f"Registered: {summary['registered_count']}")
                    print(f"Checked in (attendance): {summary['attendance_count']}")
                    print(f"No-shows: {summary['no_shows']}")
                    print(f"Available places: {summary['available_places']}")
                else:
                    if not summary["events"]:
                        print("No events found.")
                    for s in summary["events"]:
                        print(
                            f"{s['event_id']} ({s['title']}): registered {s['registered_count']}/{s['capacity']}, "
                            f"checked in {s['attendance_count']}, available {s['available_places']}"
                        )
                    t = summary["totals"]
                    print(
                        f"Totals: events {t['events']}, capacity {t['capacity']}, "
                        f"registered {t['registered_count']}, checked in {t['attendance_count']}"
                    )

            elif choice == "13":
                eid = _prompt("Enter event ID to export attendees: ")
                default_path = os.path.join("exports", f"attendees_{eid or 'all'}.csv")
                path = _prompt(f"Enter CSV output path (default: {default_path}): ") or default_path
                result = services.export_attendees_csv(eid, path)
                _print_outcome(result)

            elif choice == "14":
                path = _prompt("Enter backup file path (press Enter for timestamped backup): ")
                result = services.backup_database(path or None)
                _print_outcome(result)
                logger.info("Backup result: %s", result["status"])

            elif choice == "15":
                backup_path = _prompt("Enter backup file path to restore: ")
                target = _prompt("Enter target DB path (default: data/restored_events.db): ") or os.path.join("data", "restored_events.db")
                result = services.restore_database(backup_path, target)
                _print_outcome(result)
                logger.info("Restore result: %s -> %s (%s)", backup_path, target, result["status"])

            else:
                print("Invalid choice. Enter a number from the menu.")
        except _ExitApp:
            raise
        except Exception as exc:
            logger.exception("Unexpected error while handling menu choice %s", choice)
            print(f"Error: {exc}")


def main():
    _setup_logging()
    logger.info("Starting Event Registration System")
    try:
        services = Services()
        run_menu(services)
    except _ExitApp:
        print("Goodbye!")
        logger.info("Application closed via EOF/interrupt")


if __name__ == "__main__":
    main()
