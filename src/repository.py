"""SQLite persistence layer for the Event Registration and Check-in System."""

import os
import sqlite3
from contextlib import contextmanager

from src.models import Event, Participant, Registration, CheckIn


class Repository:
    """Encapsulates all SQLite operations with parameterized queries and transactions."""

    def __init__(self, db_path: str = "data/events.db"):
        self.db_path = db_path
        self._ensure_parent_dir(self.db_path)
        self._init_db()

    @staticmethod
    def _ensure_parent_dir(path: str):
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)

    @contextmanager
    def _conn(self, write: bool = False):
        conn = sqlite3.connect(self.db_path, timeout=30)
        try:
            conn.execute("PRAGMA foreign_keys = ON")
            if write:
                conn.isolation_level = None
                conn.execute("BEGIN IMMEDIATE")
                try:
                    yield conn
                    conn.execute("COMMIT")
                except Exception:
                    conn.execute("ROLLBACK")
                    raise
            else:
                yield conn
        finally:
            conn.close()

    def _init_db(self):
        with self._conn(write=True) as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS events (
                    event_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    capacity INTEGER NOT NULL CHECK (capacity > 0)
                )"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS participants (
                    participant_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL
                )"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS registrations (
                    event_id TEXT NOT NULL REFERENCES events(event_id),
                    participant_id TEXT NOT NULL REFERENCES participants(participant_id),
                    PRIMARY KEY (event_id, participant_id)
                )"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS checkins (
                    event_id TEXT NOT NULL REFERENCES events(event_id),
                    participant_id TEXT NOT NULL REFERENCES participants(participant_id),
                    PRIMARY KEY (event_id, participant_id)
                )"""
            )

    @staticmethod
    def _row_to_event(row) -> Event | None:
        return Event(row[0], row[1], row[2]) if row is not None else None

    def create_event(self, event_id: str, title: str, capacity: int) -> Event:
        event = Event(event_id, title, capacity)
        with self._conn(write=True) as conn:
            existing = conn.execute(
                "SELECT 1 FROM events WHERE event_id = ?", (event.event_id,)
            ).fetchone()
            if existing is not None:
                raise ValueError(f"Event ID {event.event_id} already exists")
            conn.execute(
                "INSERT INTO events (event_id, title, capacity) VALUES (?, ?, ?)",
                (event.event_id, event.title, event.capacity),
            )
        return event

    def get_event(self, event_id: str) -> Event | None:
        if not isinstance(event_id, str) or not event_id.strip():
            return None
        with self._conn() as conn:
            row = conn.execute(
                "SELECT event_id, title, capacity FROM events WHERE event_id = ?",
                (event_id.strip(),),
            ).fetchone()
        return self._row_to_event(row)

    def list_events(self) -> list[Event]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT event_id, title, capacity FROM events ORDER BY event_id"
            ).fetchall()
        return [Event(r[0], r[1], r[2]) for r in rows]

    def search_events(self, keyword: str) -> list[Event]:
        if not isinstance(keyword, str) or not keyword.strip():
            return self.list_events()
        term = f"%{keyword.strip().lower()}%"
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT event_id, title, capacity FROM events "
                "WHERE LOWER(event_id) LIKE ? OR LOWER(title) LIKE ? "
                "ORDER BY event_id",
                (term, term),
            ).fetchall()
        return [Event(r[0], r[1], r[2]) for r in rows]

    def update_event(
        self, event_id: str, title: str | None = None, capacity: int | None = None
    ) -> Event:
        with self._conn(write=True) as conn:
            row = conn.execute(
                "SELECT event_id, title, capacity FROM events WHERE event_id = ?",
                (event_id.strip() if isinstance(event_id, str) else "",),
            ).fetchone()
            if row is None:
                raise ValueError(f"Event {event_id} not found")
            new_title = row[1] if title is None else title
            new_capacity = row[2] if capacity is None else capacity
            updated = Event(row[0], new_title, new_capacity)
            reg_count = conn.execute(
                "SELECT COUNT(*) FROM registrations WHERE event_id = ?",
                (updated.event_id,),
            ).fetchone()[0]
            if updated.capacity < reg_count:
                raise ValueError(
                    f"Capacity {updated.capacity} cannot be less than current registrations ({reg_count})"
                )
            conn.execute(
                "UPDATE events SET title = ?, capacity = ? WHERE event_id = ?",
                (updated.title, updated.capacity, updated.event_id),
            )
        return updated

    def delete_event(self, event_id: str) -> bool:
        with self._conn(write=True) as conn:
            row = conn.execute(
                "SELECT 1 FROM events WHERE event_id = ?",
                (event_id.strip() if isinstance(event_id, str) else "",),
            ).fetchone()
            if row is None:
                return False
            reg_count = conn.execute(
                "SELECT COUNT(*) FROM registrations WHERE event_id = ?",
                (event_id.strip(),),
            ).fetchone()[0]
            if reg_count > 0:
                raise ValueError(
                    f"Cannot delete event {event_id.strip()}: it still has {reg_count} registration(s). Cancel registrations first."
                )
            conn.execute("DELETE FROM events WHERE event_id = ?", (event_id.strip(),))
        return True

    def participant_exists(self, participant_id: str) -> bool:
        if not isinstance(participant_id, str) or not participant_id.strip():
            return False
        with self._conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM participants WHERE participant_id = ?",
                (participant_id.strip(),),
            ).fetchone()
        return row is not None

    def get_participant(self, participant_id: str) -> Participant | None:
        if not isinstance(participant_id, str) or not participant_id.strip():
            return None
        with self._conn() as conn:
            row = conn.execute(
                "SELECT participant_id, name FROM participants WHERE participant_id = ?",
                (participant_id.strip(),),
            ).fetchone()
        return Participant(row[0], row[1]) if row is not None else None

    def create_participant(self, participant_id: str, name: str) -> Participant:
        participant = Participant(participant_id, name)
        with self._conn(write=True) as conn:
            existing = conn.execute(
                "SELECT 1 FROM participants WHERE participant_id = ?",
                (participant.participant_id,),
            ).fetchone()
            if existing is not None:
                raise ValueError(f"Participant ID {participant.participant_id} already exists")
            conn.execute(
                "INSERT INTO participants (participant_id, name) VALUES (?, ?)",
                (participant.participant_id, participant.name),
            )
        return participant

    def is_registered(self, event_id: str, participant_id: str) -> bool:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM registrations WHERE event_id = ? AND participant_id = ?",
                (event_id, participant_id),
            ).fetchone()
        return row is not None

    def is_checked_in(self, event_id: str, participant_id: str) -> bool:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM checkins WHERE event_id = ? AND participant_id = ?",
                (event_id, participant_id),
            ).fetchone()
        return row is not None

    def get_registered_count(self, event_id: str) -> int:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM registrations WHERE event_id = ?", (event_id,)
            ).fetchone()
        return row[0]

    def register_participant(self, registration: Registration) -> bool:
        if not isinstance(registration, Registration):
            raise ValueError("registration must be a Registration instance")
        eid = registration.event.event_id
        pid = registration.participant.participant_id
        with self._conn(write=True) as conn:
            row = conn.execute(
                "SELECT capacity FROM events WHERE event_id = ?", (eid,)
            ).fetchone()
            if row is None:
                raise ValueError(f"Event {eid} not found")
            capacity = row[0]

            dup = conn.execute(
                "SELECT 1 FROM registrations WHERE event_id = ? AND participant_id = ?",
                (eid, pid),
            ).fetchone()
            if dup is not None:
                return False

            count = conn.execute(
                "SELECT COUNT(*) FROM registrations WHERE event_id = ?", (eid,)
            ).fetchone()[0]
            if count >= capacity:
                return False

            conn.execute(
                "INSERT OR IGNORE INTO participants (participant_id, name) VALUES (?, ?)",
                (pid, registration.participant.name),
            )
            conn.execute(
                "INSERT INTO registrations (event_id, participant_id) VALUES (?, ?)",
                (eid, pid),
            )
            return True

    def cancel_registration(self, event_id: str, participant_id: str) -> bool:
        with self._conn(write=True) as conn:
            row = conn.execute(
                "SELECT 1 FROM registrations WHERE event_id = ? AND participant_id = ?",
                (event_id, participant_id),
            ).fetchone()
            if row is None:
                return False
            conn.execute(
                "DELETE FROM checkins WHERE event_id = ? AND participant_id = ?",
                (event_id, participant_id),
            )
            conn.execute(
                "DELETE FROM registrations WHERE event_id = ? AND participant_id = ?",
                (event_id, participant_id),
            )
            return True

    def check_in(self, check_in: CheckIn) -> bool:
        if not isinstance(check_in, CheckIn):
            raise ValueError("check_in must be a CheckIn instance")
        eid = check_in.event.event_id
        pid = check_in.participant.participant_id
        with self._conn(write=True) as conn:
            reg = conn.execute(
                "SELECT 1 FROM registrations WHERE event_id = ? AND participant_id = ?",
                (eid, pid),
            ).fetchone()
            if reg is None:
                return False
            done = conn.execute(
                "SELECT 1 FROM checkins WHERE event_id = ? AND participant_id = ?",
                (eid, pid),
            ).fetchone()
            if done is not None:
                return False
            conn.execute(
                "INSERT INTO checkins (event_id, participant_id) VALUES (?, ?)",
                (eid, pid),
            )
            return True

    def get_attendees(self, event_id: str) -> list[Participant]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT p.participant_id, p.name FROM participants p "
                "JOIN registrations r ON p.participant_id = r.participant_id "
                "WHERE r.event_id = ? ORDER BY p.participant_id",
                (event_id,),
            ).fetchall()
        return [Participant(r[0], r[1]) for r in rows]

    def get_checked_in_ids(self, event_id: str) -> list[str]:
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT participant_id FROM checkins WHERE event_id = ? ORDER BY participant_id",
                (event_id,),
            ).fetchall()
        return [r[0] for r in rows]

    def get_attendance_count(self, event_id: str) -> int:
        with self._conn() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM checkins WHERE event_id = ?", (event_id,)
            ).fetchone()
        return row[0]

    def clear_all_data(self):
        with self._conn(write=True) as conn:
            conn.execute("DELETE FROM checkins")
            conn.execute("DELETE FROM registrations")
            conn.execute("DELETE FROM participants")
            conn.execute("DELETE FROM events")

    def backup(self, backup_path: str):
        src_path = os.path.abspath(self.db_path)
        dst_path = os.path.abspath(backup_path)
        if src_path == dst_path:
            raise ValueError("Backup path must differ from the live database path")
        if not os.path.isfile(src_path):
            raise FileNotFoundError(f"Database file not found: {self.db_path}")
        self._ensure_parent_dir(backup_path)
        src = sqlite3.connect(src_path)
        dst = sqlite3.connect(dst_path)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()

    def restore(self, backup_path: str):
        src_path = os.path.abspath(backup_path)
        dst_path = os.path.abspath(self.db_path)
        if not os.path.isfile(src_path):
            raise FileNotFoundError(f"Backup file not found: {backup_path}")
        if src_path == dst_path:
            raise ValueError("Restore source and target database paths must differ")
        self._ensure_parent_dir(self.db_path)
        src = sqlite3.connect(src_path)
        dst = sqlite3.connect(dst_path)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
