"""Business rules and application services for the Event Registration System."""

import csv
import os
from datetime import datetime

from src.models import Event, Participant, Registration, CheckIn
from src.repository import Repository


def _places_remaining_text(available: int) -> str:
    if available == 1:
        return "1 place remains"
    return f"{available} places remain"


class Services:
    """Coordinates domain models and repository transactions to enforce business rules."""

    def __init__(self, repo: Repository | None = None):
        self.repo = repo or Repository()

    def create_event(self, event_id: str, title: str, capacity: int) -> Event:
        return self.repo.create_event(event_id, title, capacity)

    def get_event_details(self, event_id: str) -> dict:
        event = self.repo.get_event(event_id)
        if event is None:
            return {"status": "error", "message": f"Event {event_id} not found"}
        registered = self.repo.get_registered_count(event_id.strip())
        attended = self.repo.get_attendance_count(event_id.strip())
        return {
            "status": "ok",
            "event": event,
            "capacity": event.capacity,
            "registered_count": registered,
            "attendance_count": attended,
            "available_places": max(event.capacity - registered, 0),
        }

    def search_events(self, keyword: str) -> dict:
        events = self.repo.search_events(keyword)
        return {"status": "ok", "events": events, "count": len(events)}

    def list_events(self) -> dict:
        events = self.repo.list_events()
        return {"status": "ok", "events": events, "count": len(events)}

    def update_event(
        self, event_id: str, title: str | None = None, capacity: int | None = None
    ) -> dict:
        event = self.repo.get_event(event_id)
        if event is None:
            return {"status": "error", "message": f"Event {event_id} not found"}
        try:
            updated = self.repo.update_event(event_id, title=title, capacity=capacity)
        except ValueError as exc:
            return {"status": "rejected", "message": f"Update rejected: {exc}"}
        return {
            "status": "ok",
            "message": f"Event updated: {updated.event_id} - {updated.title} (capacity {updated.capacity})",
            "event": updated,
        }

    def delete_event(self, event_id: str) -> dict:
        try:
            deleted = self.repo.delete_event(event_id)
        except ValueError as exc:
            return {"status": "rejected", "message": str(exc)}
        if not deleted:
            return {"status": "error", "message": f"Event {event_id} not found"}
        return {"status": "ok", "message": f"Event {event_id} deleted"}

    def register_participant(self, event_id: str, participant_id: str, participant_name: str) -> dict:
        event = self.repo.get_event(event_id)
        if event is None:
            return {"status": "error", "message": f"Event {event_id} not found"}

        try:
            participant = Participant(participant_id, participant_name)
            registration = Registration(event, participant)
        except ValueError as exc:
            return {"status": "rejected", "message": f"Invalid registration input: {exc}"}

        try:
            success = self.repo.register_participant(registration)
        except ValueError as exc:
            return {"status": "rejected", "message": f"Registration refused: {exc}"}

        if success:
            registered = self.repo.get_registered_count(event.event_id)
            available = max(event.capacity - registered, 0)
            return {
                "status": "confirmed",
                "message": f"Registration confirmed; {_places_remaining_text(available)}",
                "event_id": event.event_id,
                "participant_id": participant.participant_id,
                "available_places": available,
                "registered_count": registered,
            }

        if self.repo.is_registered(event.event_id, participant.participant_id):
            reason = f"duplicate registration for participant {participant.participant_id}"
        else:
            reason = "capacity reached"
        return {
            "status": "rejected",
            "message": f"Registration refused: {reason}",
            "available_places": max(
                event.capacity - self.repo.get_registered_count(event.event_id), 0
            ),
        }

    def cancel_registration(self, event_id: str, participant_id: str) -> dict:
        event = self.repo.get_event(event_id)
        if event is None:
            return {"status": "error", "message": f"Event {event_id} not found"}
        if not isinstance(participant_id, str) or not participant_id.strip():
            return {"status": "rejected", "message": "Cancellation rejected: participant ID is required"}

        cancelled = self.repo.cancel_registration(event.event_id, participant_id.strip())
        if not cancelled:
            return {
                "status": "rejected",
                "message": f"Cancellation rejected: participant {participant_id.strip()} is not registered for {event.event_id}",
            }

        registered = self.repo.get_registered_count(event.event_id)
        available = max(event.capacity - registered, 0)
        return {
            "status": "cancelled",
            "message": f"Registration cancelled for {participant_id.strip()}; {_places_remaining_text(available)}",
            "available_places": available,
        }

    def check_in(self, event_id: str, participant_id: str) -> dict:
        event = self.repo.get_event(event_id)
        if event is None:
            return {"status": "error", "message": f"Event {event_id} not found"}
        if not isinstance(participant_id, str) or not participant_id.strip():
            return {"status": "rejected", "message": "Check-in rejected: participant ID is required"}
        pid = participant_id.strip()

        if not self.repo.is_registered(event.event_id, pid):
            return {
                "status": "rejected",
                "message": f"Check-in failed: participant {pid} is not registered for {event.event_id}",
            }

        participant = self.repo.get_participant(pid) or Participant(pid, pid)
        try:
            success = self.repo.check_in(CheckIn(event, participant))
        except ValueError as exc:
            return {"status": "rejected", "message": f"Check-in failed: {exc}"}

        if not success:
            return {
                "status": "rejected",
                "message": f"Check-in failed: participant {pid} already checked in",
            }

        count = self.repo.get_attendance_count(event.event_id)
        return {
            "status": "checked_in",
            "message": f"{pid} checked in; attendance {count}",
            "attendance_count": count,
            "participant_name": participant.name,
            "participant_id": pid,
        }

    def list_attendees(self, event_id: str) -> dict:
        event = self.repo.get_event(event_id)
        if event is None:
            return {"status": "error", "message": f"Event {event_id} not found"}

        attendees = self.repo.get_attendees(event.event_id)
        checked_in_ids = self.repo.get_checked_in_ids(event.event_id)
        count = self.repo.get_attendance_count(event.event_id)
        registered_count = self.repo.get_registered_count(event.event_id)
        return {
            "status": "ok",
            "event_id": event.event_id,
            "title": event.title,
            "attendees": attendees,
            "checked_in_ids": checked_in_ids,
            "attendance_count": count,
            "registered_count": registered_count,
            "available_places": max(event.capacity - registered_count, 0),
            "capacity": event.capacity,
        }

    def get_available_places(self, event_id: str) -> dict:
        event = self.repo.get_event(event_id)
        if event is None:
            return {"status": "error", "message": f"Event {event_id} not found"}
        registered = self.repo.get_registered_count(event.event_id)
        attended = self.repo.get_attendance_count(event.event_id)
        return {
            "status": "ok",
            "event_id": event.event_id,
            "available_places": max(event.capacity - registered, 0),
            "capacity": event.capacity,
            "registered_count": registered,
            "attendance_count": attended,
        }

    def _event_summary(self, event: Event) -> dict:
        registered = self.repo.get_registered_count(event.event_id)
        attended = self.repo.get_attendance_count(event.event_id)
        return {
            "event_id": event.event_id,
            "title": event.title,
            "capacity": event.capacity,
            "registered_count": registered,
            "attendance_count": attended,
            "no_shows": max(registered - attended, 0),
            "available_places": max(event.capacity - registered, 0),
        }

    def get_attendance_summary(self, event_id: str | None = None) -> dict:
        if event_id is not None and str(event_id).strip():
            event = self.repo.get_event(event_id)
            if event is None:
                return {"status": "error", "message": f"Event {event_id} not found"}
            return {"status": "ok", **self._event_summary(event)}

        events = [self._event_summary(e) for e in self.repo.list_events()]
        totals = {
            "events": len(events),
            "capacity": sum(e["capacity"] for e in events),
            "registered_count": sum(e["registered_count"] for e in events),
            "attendance_count": sum(e["attendance_count"] for e in events),
            "available_places": sum(e["available_places"] for e in events),
        }
        return {"status": "ok", "events": events, "totals": totals}

    def export_attendees_csv(self, event_id: str, file_path: str) -> dict:
        report = self.list_attendees(event_id)
        if report["status"] == "error":
            return report
        if not isinstance(file_path, str) or not file_path.strip():
            return {"status": "error", "message": "Export file path is required"}

        path = file_path.strip()
        parent = os.path.dirname(os.path.abspath(path))
        os.makedirs(parent, exist_ok=True)
        checked_in = set(report["checked_in_ids"])
        try:
            with open(path, "w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow(["event_id", "event_title", "participant_id", "name", "checked_in"])
                for person in report["attendees"]:
                    writer.writerow([
                        report["event_id"],
                        report["title"],
                        person.participant_id,
                        person.name,
                        "yes" if person.participant_id in checked_in else "no",
                    ])
        except OSError as exc:
            return {"status": "error", "message": f"Export failed: {exc}"}

        return {
            "status": "ok",
            "message": f"Exported {len(report['attendees'])} attendee row(s) to {path}",
            "file_path": path,
            "rows": len(report["attendees"]),
        }

    def backup_database(self, backup_path: str | None = None) -> dict:
        if not backup_path or not backup_path.strip():
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = os.path.join("backups", f"events_{stamp}.db")
        try:
            self.repo.backup(backup_path.strip())
        except (OSError, ValueError) as exc:
            return {"status": "error", "message": f"Backup failed: {exc}"}
        return {
            "status": "ok",
            "message": f"Backup created: {backup_path.strip()}",
            "backup_path": backup_path.strip(),
        }

    def restore_database(self, backup_path: str, target_db_path: str | None = None) -> dict:
        if not backup_path or not backup_path.strip():
            return {"status": "error", "message": "Backup file path is required"}
        target = (target_db_path or self.repo.db_path).strip()
        target_repo = self.repo if os.path.abspath(target) == os.path.abspath(self.repo.db_path) else Repository(db_path=target)
        try:
            target_repo.restore(backup_path.strip())
        except (OSError, ValueError) as exc:
            return {"status": "error", "message": f"Restore failed: {exc}"}
        return {
            "status": "ok",
            "message": f"Database restored from {backup_path.strip()} to {target}",
            "target_db_path": target,
        }
