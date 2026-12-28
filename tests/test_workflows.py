import csv
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.repository import Repository
from src.services import Services
from src.seed import seed_database, load_seed_data
from tests.test_models import TempDbTestCase


class TestBusinessRulesAndAtomicity(TempDbTestCase):
    def setUp(self):
        super().setUp()
        self.repo = Repository(db_path=self.db_path)
        self.svc = Services(self.repo)
        self.svc.create_event("EV101", "Python Workshop", 2)

    def test_main_workflow_messages_match_specification(self):
        r = self.svc.register_participant("EV101", "P101", "Alice")
        self.assertEqual(r["status"], "confirmed")
        self.assertIn("Registration confirmed; 1 place remains", r["message"])

        c = self.svc.check_in("EV101", "P101")
        self.assertEqual(c["status"], "checked_in")
        self.assertEqual(c["message"], "P101 checked in; attendance 1")

    def test_duplicate_registration_rejected_and_data_unchanged(self):
        self.svc.register_participant("EV101", "P101", "Alice")
        before_reg = self.repo.get_registered_count("EV101")
        before_att = self.repo.get_attendance_count("EV101")

        r2 = self.svc.register_participant("EV101", "P101", "Alice")
        self.assertEqual(r2["status"], "rejected")
        self.assertEqual(self.repo.get_registered_count("EV101"), before_reg)
        self.assertEqual(self.repo.get_attendance_count("EV101"), before_att)
        self.assertEqual(len(self.repo.get_attendees("EV101")), 1)

    def test_capacity_reached_leaves_database_unchanged(self):
        self.svc.register_participant("EV101", "P101", "Alice")
        self.svc.register_participant("EV101", "P102", "Bob")

        rejected = self.svc.register_participant("EV101", "P999", "New Person")
        self.assertEqual(rejected["status"], "rejected")
        self.assertFalse(
            self.repo.participant_exists("P999"),
            "Rejected registration must not save a new participant row",
        )
        self.assertEqual(self.repo.get_registered_count("EV101"), 2)

    def test_blank_participant_inputs_rejected_without_writes(self):
        for pid, name in (("", "Alice"), ("P1", ""), ("   ", "Alice"), ("P1", "   ")):
            res = self.svc.register_participant("EV101", pid, name)
            self.assertEqual(res["status"], "rejected")
        self.assertEqual(self.repo.get_registered_count("EV101"), 0)
        self.assertFalse(self.repo.participant_exists("P1"))

    def test_invalid_event_creation_rejected_and_duplicate_id(self):
        with self.assertRaises(ValueError):
            self.svc.create_event("", "Blank ID", 2)
        with self.assertRaises(ValueError):
            self.svc.create_event("EV_BAD", "", 2)
        with self.assertRaises(ValueError):
            self.svc.create_event("EV_BAD", "Bad Cap", 0)
        with self.assertRaises(ValueError):
            self.svc.create_event("EV101", "Duplicate", 5)
        self.assertEqual(len(self.repo.list_events()), 1)

    def test_available_places_tracks_registrations_not_checkins(self):
        self.assertEqual(self.svc.get_available_places("EV101")["available_places"], 2)
        self.svc.register_participant("EV101", "P101", "Alice")
        self.assertEqual(self.svc.get_available_places("EV101")["available_places"], 1)
        self.svc.check_in("EV101", "P101")
        self.assertEqual(
            self.svc.get_available_places("EV101")["available_places"],
            1,
            "Checking in must not free a registration slot",
        )
        self.svc.register_participant("EV101", "P102", "Bob")
        self.assertEqual(self.svc.get_available_places("EV101")["available_places"], 0)
        self.assertEqual(self.svc.get_available_places("EV101")["attendance_count"], 1)

    def test_cancel_registration_frees_slot_and_updates_checkin(self):
        self.svc.register_participant("EV101", "P101", "Alice")
        self.svc.register_participant("EV101", "P102", "Bob")
        self.svc.check_in("EV101", "P101")

        res = self.svc.cancel_registration("EV101", "P101")
        self.assertEqual(res["status"], "cancelled")
        self.assertEqual(res["available_places"], 1)
        self.assertFalse(self.repo.is_registered("EV101", "P101"))
        self.assertFalse(self.repo.is_checked_in("EV101", "P101"))
        self.assertEqual(self.repo.get_attendance_count("EV101"), 0)
        self.assertEqual(self.svc.get_available_places("EV101")["available_places"], 1)

        r_new = self.svc.register_participant("EV101", "P103", "Charlie")
        self.assertEqual(r_new["status"], "confirmed")

        again = self.svc.cancel_registration("EV101", "P101")
        self.assertEqual(again["status"], "rejected")

    def test_check_in_rules(self):
        unreg = self.svc.check_in("EV101", "P999")
        self.assertEqual(unreg["status"], "rejected")

        self.svc.register_participant("EV101", "P101", "Alice")
        ok = self.svc.check_in("EV101", "P101")
        self.assertEqual(ok["status"], "checked_in")
        self.assertEqual(ok["participant_name"], "Alice")

        dup = self.svc.check_in("EV101", "P101")
        self.assertEqual(dup["status"], "rejected")
        self.assertEqual(self.repo.get_attendance_count("EV101"), 1)

    def test_missing_id_unknown_999_never_crashes(self):
        missing = "UNKNOWN-999"
        calls = [
            lambda: self.svc.register_participant(missing, "P1", "Alice"),
            lambda: self.svc.cancel_registration(missing, "P1"),
            lambda: self.svc.check_in(missing, "P1"),
            lambda: self.svc.list_attendees(missing),
            lambda: self.svc.get_available_places(missing),
            lambda: self.svc.get_attendance_summary(missing),
            lambda: self.svc.get_event_details(missing),
            lambda: self.svc.update_event(missing, title="X"),
            lambda: self.svc.delete_event(missing),
            lambda: self.svc.export_attendees_csv(missing, os.path.join(self.tmp_dir, "x.csv")),
        ]
        for fn in calls:
            res = fn()
            self.assertEqual(res["status"], "error")
            self.assertIn("not found", res["message"].lower())
        self.assertFalse(os.path.exists(os.path.join(self.tmp_dir, "x.csv")))

    def test_search_update_delete_events(self):
        found = self.svc.search_events("EV101")["events"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].title, "Python Workshop")
        self.assertEqual(len(self.svc.search_events("workshop")["events"]), 1)
        self.assertEqual(len(self.svc.search_events("zzz-no-match")["events"]), 0)

        upd = self.svc.update_event("EV101", title="Advanced Python", capacity=3)
        self.assertEqual(upd["status"], "ok")
        self.assertEqual(self.repo.get_event("EV101").title, "Advanced Python")
        self.assertEqual(self.repo.get_event("EV101").capacity, 3)

        self.svc.register_participant("EV101", "P101", "Alice")
        self.svc.register_participant("EV101", "P102", "Bob")
        bad_cap = self.svc.update_event("EV101", capacity=1)
        self.assertEqual(bad_cap["status"], "rejected")
        self.assertEqual(self.repo.get_event("EV101").capacity, 3)

        del_blocked = self.svc.delete_event("EV101")
        self.assertEqual(del_blocked["status"], "rejected")
        self.assertIsNotNone(self.repo.get_event("EV101"))
        self.assertEqual(self.repo.get_registered_count("EV101"), 2)

        self.svc.cancel_registration("EV101", "P101")
        self.svc.cancel_registration("EV101", "P102")
        del_ok = self.svc.delete_event("EV101")
        self.assertEqual(del_ok["status"], "ok")
        self.assertIsNone(self.repo.get_event("EV101"))

    def test_attendance_summary_and_list_report(self):
        self.svc.create_event("EV102", "Small Room", 1)
        self.svc.register_participant("EV101", "P101", "Alice")
        self.svc.register_participant("EV101", "P102", "Bob")
        self.svc.check_in("EV101", "P101")

        one = self.svc.get_attendance_summary("EV101")
        self.assertEqual(one["registered_count"], 2)
        self.assertEqual(one["attendance_count"], 1)
        self.assertEqual(one["no_shows"], 1)
        self.assertEqual(one["available_places"], 0)

        all_s = self.svc.get_attendance_summary()
        self.assertEqual(all_s["totals"]["events"], 2)
        self.assertEqual(all_s["totals"]["registered_count"], 2)
        self.assertEqual(all_s["totals"]["attendance_count"], 1)

        report = self.svc.list_attendees("EV101")
        self.assertEqual(len(report["attendees"]), 2)
        self.assertEqual(report["checked_in_ids"], ["P101"])

    def test_csv_export(self):
        self.svc.register_participant("EV101", "P101", "Alice")
        self.svc.check_in("EV101", "P101")
        out = os.path.join(self.tmp_dir, "exports", "roster.csv")
        res = self.svc.export_attendees_csv("EV101", out)
        self.assertEqual(res["status"], "ok")
        with open(out, newline="", encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
        self.assertEqual(rows[0], ["event_id", "event_title", "participant_id", "name", "checked_in"])
        self.assertEqual(rows[1], ["EV101", "Python Workshop", "P101", "Alice", "yes"])


class TestPersistenceAndBackup(TempDbTestCase):
    def test_persistence_across_restart(self):
        repo1 = Repository(db_path=self.db_path)
        svc1 = Services(repo1)
        svc1.create_event("EV101", "Python Workshop", 2)
        svc1.register_participant("EV101", "P101", "Alice")
        svc1.check_in("EV101", "P101")

        repo2 = Repository(db_path=self.db_path)
        svc2 = Services(repo2)
        ev = repo2.get_event("EV101")
        self.assertIsNotNone(ev)
        self.assertEqual(ev.title, "Python Workshop")
        self.assertTrue(repo2.is_registered("EV101", "P101"))
        self.assertEqual(svc2.get_attendance_summary("EV101")["attendance_count"], 1)

    def test_backup_and_restore_to_separate_file(self):
        repo = Repository(db_path=self.db_path)
        svc = Services(repo)
        svc.create_event("EV101", "Python Workshop", 2)
        svc.register_participant("EV101", "P101", "Alice")

        backup_path = os.path.join(self.tmp_dir, "backups", "b1.db")
        repo.backup(backup_path)
        self.assertTrue(os.path.isfile(backup_path))

        restored_path = os.path.join(self.tmp_dir, "restored", "separate.db")
        target_repo = Repository(db_path=restored_path)
        target_repo.restore(backup_path)
        got = target_repo.get_event("EV101")
        self.assertIsNotNone(got)
        self.assertEqual(got.title, "Python Workshop")
        self.assertTrue(target_repo.is_registered("EV101", "P101"))

        svc_restore = Services(repo)
        res = svc_restore.restore_database(backup_path, restored_path)
        self.assertEqual(res["status"], "ok")

        res_missing = svc_restore.restore_database(os.path.join(self.tmp_dir, "nope.db"), restored_path)
        self.assertEqual(res_missing["status"], "error")

    def test_backup_service_default_path_and_overwrite_restore(self):
        cwd = os.getcwd()
        os.chdir(self.tmp_dir)
        try:
            repo = Repository(db_path=os.path.join(self.tmp_dir, "live.db"))
            svc = Services(repo)
            svc.create_event("EV55", "Backup Event", 5)
            res = svc.backup_database()
            self.assertEqual(res["status"], "ok")
            self.assertTrue(os.path.isfile(res["backup_path"]))

            svc.delete_event("EV55")
            self.assertIsNone(repo.get_event("EV55"))
            res2 = svc.restore_database(res["backup_path"])
            self.assertEqual(res2["status"], "ok")
            self.assertIsNotNone(repo.get_event("EV55"))
        finally:
            os.chdir(cwd)


class TestSeedData(TempDbTestCase):
    def test_seed_and_idempotency(self):
        seed_file = load_seed_data()
        self.assertGreaterEqual(len(seed_file["events"]), 3)

        first = seed_database(db_path=self.db_path)
        self.assertEqual(first["events_created"], len(seed_file["events"]))
        self.assertGreater(first["registrations_added"], 0)
        self.assertGreater(first["checkins_added"], 0)

        repo = Repository(db_path=self.db_path)
        before_events = len(repo.list_events())
        second = seed_database(db_path=self.db_path)
        self.assertEqual(second["events_created"], 0)
        self.assertEqual(len(repo.list_events()), before_events)

    def test_seed_reset_restores_clean_fictional_state(self):
        seed_database(db_path=self.db_path)
        svc = Services(Repository(db_path=self.db_path))
        svc.create_event("EV999", "Temporary Extra Event", 5)

        summary = seed_database(db_path=self.db_path, reset=True)
        self.assertGreater(summary["events_created"], 0)
        self.assertIsNone(svc.repo.get_event("EV999"))
        self.assertIsNotNone(svc.repo.get_event("EV201"))


if __name__ == "__main__":
    unittest.main()
