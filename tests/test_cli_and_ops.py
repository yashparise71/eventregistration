import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.repository import Repository
from src.services import Services
from tests.test_models import TempDbTestCase

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _find_bash():
    found = shutil.which("bash")
    if found:
        return found
    for candidate in (
        r"C:\Program Files\Git\bin\bash.exe",
        r"C:\Program Files (x86)\Git\bin\bash.exe",
    ):
        if os.path.isfile(candidate):
            return candidate
    return None


BASH = _find_bash()


class TestCLIIntegration(TempDbTestCase):
    def _run(self, args, input_text="", cwd=None, extra_env=None):
        workdir = str(cwd or Path(self.tmp_dir) / "cli_ws")
        os.makedirs(workdir, exist_ok=True)
        env = os.environ.copy()
        env["PYTHONPATH"] = str(PROJECT_ROOT) + (
            os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
        )
        if extra_env:
            env.update(extra_env)
        proc = subprocess.run(
            [sys.executable] + args,
            input=input_text,
            text=True,
            capture_output=True,
            cwd=workdir,
            env=env,
            timeout=30,
        )
        return proc, workdir

    def test_full_cli_acceptance_workflow(self):
        lines = [
            "1", "EV101", "Python Workshop", "2",
            "1", "EV101", "Duplicate Event", "5",
            "1", "   ", "Blank ID Event", "5",
            "1", "EV_BAD", "Bad Capacity", "-3",
            "2", "EV101", "P101", "Alice",
            "2", "EV101", "P101", "Alice",
            "2", "UNKNOWN-999", "P9", "Ghost",
            "3", "EV101", "P101",
            "5", "EV101",
            "4", "EV101",
            "7", "EV101", "P101",
            "2", "EV101", "P102", "Bob",
            "8", "EV101",
            "10", "EV101", "New Title Python", "3",
            "12", "EV101",
            "13", "EV101", "",
            "14", "backup_test.db",
            "15", "backup_test.db", "restored_test.db",
            "6",
        ]
        proc, workdir = self._run(["-m", "src.main"], "\n".join(lines) + "\n")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stderr, "", f"Unexpected stderr: {proc.stderr}")

        out = proc.stdout
        self.assertIn("Event created; 2 places", out)
        self.assertIn("Registration confirmed; 1 place remains", out)
        self.assertIn("P101 checked in; attendance 1", out)
        self.assertIn("Rejected:", out)
        self.assertIn("not found", out.lower())
        self.assertIn("Attendance Summary", out)
        self.assertIn("Backup created", out)
        self.assertIn("restored", out.lower())
        self.assertIn("Goodbye!", out)

        restored_db = Path(workdir) / "restored_test.db"
        self.assertTrue(restored_db.is_file())
        restored_repo = Repository(db_path=str(restored_db))
        restored_event = restored_repo.get_event("EV101")
        self.assertIsNotNone(restored_event)
        self.assertEqual(restored_event.title, "New Title Python")
        self.assertEqual(restored_event.capacity, 3)
        self.assertTrue(restored_repo.is_registered("EV101", "P102"))
        self.assertFalse(restored_repo.is_registered("EV101", "P101"))

        csv_path = Path(workdir) / "exports" / "attendees_EV101.csv"
        self.assertTrue(csv_path.is_file())
        self.assertTrue((Path(workdir) / "logs" / "app.log").is_file())

    def test_persistence_across_cli_restarts(self):
        proc1, workdir = self._run(
            ["-m", "src.main"],
            "1\nEV101\nPython Workshop\n2\n2\nEV101\nP101\nAlice\n6\n",
        )
        self.assertEqual(proc1.returncode, 0, proc1.stderr)
        self.assertTrue((Path(workdir) / "data" / "events.db").is_file())

        proc2, _ = self._run(["-m", "src.main"], "4\nEV101\n5\nEV101\n6\n", cwd=workdir)
        self.assertEqual(proc2.returncode, 0, proc2.stderr)
        self.assertIn("Alice", proc2.stdout)
        self.assertIn("Available places for EV101: 1", proc2.stdout)

    def test_direct_script_invocation_and_clean_eof(self):
        proc, _ = self._run(
            [str(PROJECT_ROOT / "src" / "main.py")], "6\n"
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Goodbye!", proc.stdout)

        proc_eof, _ = self._run(["-m", "src.main"], "")
        self.assertEqual(proc_eof.returncode, 0, proc_eof.stderr)
        self.assertIn("Goodbye!", proc_eof.stdout)
        self.assertNotIn("Traceback", proc_eof.stderr)

    def test_seed_cli_reset_confirmation_protects_data(self):
        db = str(Path(self.tmp_dir) / "seed_cli.db")
        p1, _ = self._run(["-m", "src.seed", "--db", db])
        self.assertEqual(p1.returncode, 0, p1.stderr)

        repo = Repository(db_path=db)
        repo.create_event("KEEPME", "Keep This Event", 5)

        p_cancel, _ = self._run(["-m", "src.seed", "--db", db, "--reset"], "n\n")
        self.assertNotEqual(p_cancel.returncode, 0)
        self.assertIsNotNone(Repository(db_path=db).get_event("KEEPME"))

        p_reset, _ = self._run(["-m", "src.seed", "--db", db, "--reset", "--yes"])
        self.assertEqual(p_reset.returncode, 0, p_reset.stderr)
        repo_after = Repository(db_path=db)
        self.assertIsNone(repo_after.get_event("KEEPME"))
        self.assertIsNotNone(repo_after.get_event("EV201"))


@unittest.skipIf(BASH is None, "bash is not available on this machine")
class TestShellScripts(TempDbTestCase):
    def _bash(self, script_path: str, args=(), env=None, input_text=None, cwd=None):
        run_env = os.environ.copy()
        if env:
            run_env.update(env)
        return subprocess.run(
            [BASH, Path(script_path).as_posix()] + [str(a) for a in args],
            input=input_text,
            text=True,
            capture_output=True,
            cwd=str(cwd or self.tmp_dir),
            env=run_env,
            timeout=60,
        )

    def test_run_sh_from_other_directory_in_isolated_copy(self):
        project_copy = Path(self.tmp_dir) / "project_copy"
        shutil.copytree(PROJECT_ROOT / "scripts", project_copy / "scripts")
        shutil.copytree(
            PROJECT_ROOT / "src",
            project_copy / "src",
            ignore=shutil.ignore_patterns("__pycache__"),
        )

        proc = self._bash(
            str(project_copy / "scripts" / "run.sh"),
            input_text="1\nEV101\nPython Workshop\n2\n6\n",
            cwd=self.tmp_dir,
        )
        self.assertEqual(proc.returncode, 0, f"{proc.stdout}\n{proc.stderr}")
        self.assertIn("Event created; 2 places", proc.stdout)
        self.assertTrue((project_copy / "data" / "events.db").is_file())
        self.assertFalse((Path(self.tmp_dir) / "data" / "events.db").exists())

    def test_backup_retention_and_restore_scripts(self):
        src_db = str(Path(self.tmp_dir) / "stopped.db")
        repo = Repository(db_path=src_db)
        Services(repo).create_event("EV101", "Python Workshop", 2)

        backups_dir = Path(self.tmp_dir) / "backups"
        env = {
            "BACKUP_DIR": backups_dir.as_posix(),
        }
        script = str(PROJECT_ROOT / "scripts" / "backup.sh")

        for _ in range(7):
            proc = self._bash(script, args=[Path(src_db).as_posix()], env=env)
            self.assertEqual(proc.returncode, 0, f"{proc.stdout}\n{proc.stderr}")

        kept = list(backups_dir.glob("events_*.db"))
        self.assertEqual(len(kept), 5, f"Expected last 5 backups retained, found {len(kept)}")

        missing = self._bash(
            script, args=[Path(self.tmp_dir, "missing.db").as_posix()], env=env
        )
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn("Error", missing.stderr)

        latest_backup = sorted(kept, key=lambda p: p.stat().st_mtime)[-1]
        target = Path(self.tmp_dir) / "restored_out" / "separate.db"
        restore_script = str(PROJECT_ROOT / "scripts" / "restore.sh")
        r_ok = self._bash(
            restore_script,
            args=[latest_backup.as_posix(), target.as_posix()],
        )
        self.assertEqual(r_ok.returncode, 0, f"{r_ok.stdout}\n{r_ok.stderr}")
        self.assertTrue(target.is_file())

        restored_repo = Repository(db_path=str(target))
        got = restored_repo.get_event("EV101")
        self.assertIsNotNone(got)
        self.assertEqual(got.title, "Python Workshop")
        self.assertTrue(Path(src_db).is_file(), "Source DB must remain unchanged")

        r_noargs = self._bash(restore_script)
        self.assertNotEqual(r_noargs.returncode, 0)
        self.assertIn("Usage", r_noargs.stderr)

    def test_backup_and_restore_default_separate_target(self):
        project_copy = Path(self.tmp_dir) / "project_ops"
        shutil.copytree(PROJECT_ROOT / "scripts", project_copy / "scripts")
        shutil.copytree(
            PROJECT_ROOT / "src",
            project_copy / "src",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        db = project_copy / "data" / "events.db"
        Services(Repository(db_path=str(db))).create_event("EV77", "Ops Event", 4)

        b_proc = self._bash(str(project_copy / "scripts" / "backup.sh"))
        self.assertEqual(b_proc.returncode, 0, b_proc.stderr)

        backups = list((project_copy / "backups").glob("events_*.db"))
        self.assertEqual(len(backups), 1)

        r_proc = self._bash(
            str(project_copy / "scripts" / "restore.sh"),
            args=[backups[0].as_posix()],
        )
        self.assertEqual(r_proc.returncode, 0, r_proc.stderr)
        separate = project_copy / "data" / "restored_events.db"
        self.assertTrue(separate.is_file())
        self.assertIsNotNone(Repository(db_path=str(separate)).get_event("EV77"))


if __name__ == "__main__":
    unittest.main()
