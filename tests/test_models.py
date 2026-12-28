import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.models import Event, Participant, Registration, CheckIn
from src.repository import Repository
from src.services import Services


class TempDbTestCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp_dir = self._tmp.name
        self.db_path = os.path.join(self.tmp_dir, "test.db")


class TestModels(unittest.TestCase):
    def test_event_creation(self):
        e = Event("EV101", "Python Workshop", 2)
        self.assertEqual(e.event_id, "EV101")
        self.assertEqual(e.title, "Python Workshop")
        self.assertEqual(e.capacity, 2)

    def test_participant_creation(self):
        p = Participant("P101", "Alice")
        self.assertEqual(p.participant_id, "P101")
        self.assertEqual(p.name, "Alice")

    def test_registration_repr(self):
        e = Event("EV101", "Python Workshop", 2)
        p = Participant("P101", "Alice")
        r = Registration(e, p)
        self.assertIn("EV101", repr(r))
        self.assertIs(r.event, e)
        self.assertIs(r.participant, p)

    def test_check_in_model(self):
        e = Event("EV101", "Python Workshop", 2)
        p = Participant("P101", "Alice")
        ci = CheckIn(e, p)
        self.assertIn("EV101", repr(ci))
        self.assertIn("P101", repr(ci))

    def test_blank_and_whitespace_ids_rejected(self):
        for bad in ("", "   ", None, 123):
            with self.assertRaises(ValueError):
                Event(bad, "Python Workshop", 2)
            with self.assertRaises(ValueError):
                Participant(bad, "Alice")

    def test_blank_title_and_name_rejected(self):
        with self.assertRaises(ValueError):
            Event("EV101", "", 2)
        with self.assertRaises(ValueError):
            Event("EV101", "   ", 2)
        with self.assertRaises(ValueError):
            Participant("P101", "")
        with self.assertRaises(ValueError):
            Participant("P101", "   ")

    def test_invalid_capacity_rejected(self):
        for bad in (0, -5, 2.5, "3", True, None):
            with self.assertRaises(ValueError):
                Event("EV101", "Python Workshop", bad)

    def test_setter_validation_and_encapsulation(self):
        e = Event("EV101", "Python Workshop", 2)
        with self.assertRaises(ValueError):
            e.capacity = -1
        with self.assertRaises(ValueError):
            e.title = "  "
        self.assertEqual(e.capacity, 2)
        self.assertEqual(e.title, "Python Workshop")
        with self.assertRaises(AttributeError):
            e.event_id = "EV999"

    def test_composition_type_validation(self):
        with self.assertRaises(ValueError):
            Registration("not an event", Participant("P101", "Alice"))
        with self.assertRaises(ValueError):
            CheckIn(Event("EV101", "Python Workshop", 2), "not a participant")


class TestRepository(TempDbTestCase):
    def setUp(self):
        super().setUp()
        self.repo = Repository(db_path=self.db_path)

    def test_creates_missing_parent_directory(self):
        nested = os.path.join(self.tmp_dir, "a", "b", "nested.db")
        repo = Repository(db_path=nested)
        self.assertIsNone(repo.get_event("MISSING"))
        self.assertIsNotNone(repo.create_event("NESTED1", "Nested Event", 3))
        self.assertIsNotNone(repo.get_event("NESTED1"))
        self.assertTrue(os.path.isfile(nested))

    def test_create_and_get_event(self):
        e = self.repo.create_event("EV101", "Python Workshop", 2)
        self.assertIsNotNone(e)
        got = self.repo.get_event("EV101")
        self.assertIsNotNone(got)
        self.assertEqual(got.title, "Python Workshop")

    def test_capacity_check(self):
        self.repo.create_event("EV101", "Python Workshop", 1)
        p = Participant("P101", "Alice")
        reg = Registration(self.repo.get_event("EV101"), p)
        result = self.repo.register_participant(reg)
        self.assertTrue(result)

    def test_duplicate_registration(self):
        self.repo.create_event("EV101", "Python Workshop", 5)
        p = Participant("P101", "Alice")
        reg1 = Registration(self.repo.get_event("EV101"), p)
        self.repo.register_participant(reg1)
        reg2 = Registration(self.repo.get_event("EV101"), p)
        result = self.repo.register_participant(reg2)
        self.assertFalse(result)

    def test_foreign_keys_enforced(self):
        import sqlite3
        with self.assertRaises(sqlite3.IntegrityError):
            with self.repo._conn(write=True) as conn:
                conn.execute(
                    "INSERT INTO registrations (event_id, participant_id) VALUES (?, ?)",
                    ("GHOST_EVENT", "GHOST_PART"),
                )


class TestServices(TempDbTestCase):
    def setUp(self):
        super().setUp()
        self.repo = Repository(db_path=self.db_path)
        self.svc = Services(self.repo)

    def test_full_workflow(self):
        self.svc.repo.create_event("EV101", "Python Workshop", 2)

        r1 = self.svc.register_participant("EV101", "P101", "Alice")
        self.assertEqual(r1["status"], "confirmed")
        self.assertEqual(r1["available_places"], 1)

        r2 = self.svc.register_participant("EV101", "P201", "Bob")
        self.assertEqual(r2["status"], "confirmed")
        self.assertEqual(r2["available_places"], 0)

        r3 = self.svc.register_participant("EV101", "P301", "Charlie")
        self.assertEqual(r3["status"], "rejected")

        c1 = self.svc.check_in("EV101", "P101")
        self.assertEqual(c1["status"], "checked_in")

        report = self.svc.list_attendees("EV101")
        self.assertEqual(report["attendance_count"], 1)
        self.assertEqual(report["capacity"], 2)
        self.assertEqual(report["registered_count"], 2)

        avail = self.svc.get_available_places("EV101")
        self.assertEqual(avail["available_places"], 0)

        r4 = self.svc.register_participant("EV101", "P101", "Alice")
        self.assertEqual(r4["status"], "rejected")


if __name__ == "__main__":
    unittest.main()
