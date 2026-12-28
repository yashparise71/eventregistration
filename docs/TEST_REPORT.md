# Test Report

**Project:** Event Registration and Check-in System  
**Verification command (`Requirement.docx`):** `python -m unittest discover -s tests`  
**Detailed command:** `python -m unittest discover -s tests -v`

## 1. Test Environment and Latest Result

- **OS:** Windows (`win32`), PowerShell 5.1 (shell scripts also exercised through Git Bash `C:\Program Files\Git\bin\bash.exe`).
- **Python:** 3.14.8
- **SQLite:** 3.50.4
- **External packages:** None (standard library only).

Latest run:

```text
$ python -m unittest discover -s tests
.......................................
----------------------------------------------------------------------
Ran 39 tests in 8.065s

OK
```

**Result:** **39 / 39 passed (0 failures, 0 errors, 0 skipped)** in the verification environment.

## 2. Test Files and Coverage Summary

| Test File | Test Classes | Count | Scope |
|---|---|---|---|
| `tests/test_models.py` | `TestModels`, `TestRepository`, `TestServices` | 15 | Domain validation, encapsulation, composition types, schema/FK/persistence primitives, repository CRUD basics, service baseline workflow |
| `tests/test_workflows.py` | `TestBusinessRulesAndAtomicity`, `TestPersistenceAndBackup`, `TestSeedData` | 15 | Business rules, exact messages, atomicity/no partial writes, cancel, check-in rules, `UNKNOWN-999`, search/update/delete, summaries, CSV, restart persistence, backup/restore, seed idempotency and reset |
| `tests/test_cli_and_ops.py` | `TestCLIIntegration`, `TestShellScripts` | 9 | Real subprocess CLI runs, restart persistence via CLI, direct script fallback, EOF safety, seed CLI confirmation, `run.sh`, `backup.sh` (retention + errors), `restore.sh` (explicit and default separate target) |
| **Total** | **8 test classes** | **39** | Unit + integration + end-to-end terminal + operations |

## 3. Requirement Traceability and Expected vs Actual Matrix

Mapped directly to the Phase 4 test table and Phase 2/3 task verification items in `Requirement.docx`.

| Requirement / Phase 4 Test | Input / Scenario | Expected Result | Actual Result | Test Evidence | Status |
|---|---|---|---|---|---|
| Primary record / Task 1 | Create `EV101`, `Python Workshop`, `2` | Event created; 2 places; required fields validated | Output contains `Event created; 2 places (EV101 - Python Workshop)` | `test_full_cli_acceptance_workflow`, `test_event_creation` | PASS |
| Main workflow | Capacity 2, register `EV101`, `P101` | `Registration confirmed; 1 place remains` | Message is exactly `Registration confirmed; 1 place remains` | `test_main_workflow_messages_match_specification`, CLI test | PASS |
| Rule violation (duplicate) | Register `P101` twice | Rejected; saved data unchanged | Status `rejected`; registered count stays 1; no extra rows | `test_duplicate_registration_rejected_and_data_unchanged` | PASS |
| Rule violation (capacity) | Capacity 2 full; register new `P999` | Rejected; saved data unchanged (no partial writes) | Status `rejected`; `participant_exists("P999")` is `False`; registered count still 2 | `test_capacity_reached_leaves_database_unchanged` | PASS |
| Secondary workflow (check-in) | Check in `EV101`, `P101` | `P101 checked in; attendance 1` | `result["message"] == "P101 checked in; attendance 1"`, participant name available separately | `test_main_workflow_messages_match_specification`, `test_check_in_rules` | PASS |
| Duplicate event ID | Repeat existing event ID | Rejected | Prints `Rejected: Event ID EV101 already exists`; 1 event remains | `test_invalid_event_creation_rejected_and_duplicate_id`, CLI test | PASS |
| Blank / invalid inputs (Task 2) | Blank ID `""` / `"   "`, blank title, capacity `0`, `-5`, `2.5`, `True` | Blank ID and invalid values rejected | `ValueError` raised in models; CLI prints `Rejected:` and continues | `test_blank_and_whitespace_ids_rejected`, `test_invalid_capacity_rejected`, CLI test | PASS |
| Missing ID | `UNKNOWN-999` across all event operations | Not found, no crash | All return `status="error"`, message contains `not found`; CLI prints `Error: Event UNKNOWN-999 not found` and continues | `test_missing_id_unknown_999_never_crashes`, CLI test | PASS |
| Persistence | Save, exit, restart | Record remains | Event, participant, registration, and check-in found after new `Repository` and new CLI process | `test_persistence_across_restart`, `test_persistence_across_cli_restarts` | PASS |
| Task 3 verification | Repository create/read | Saved record retrieved | `create_event` then `get_event("EV101")` returns title `Python Workshop` | `test_create_and_get_event` | PASS |
| Task 4 verification | Search for `EV101` | Event and places displayed | Search returns `EV101` with capacity and available places shown | `test_search_update_delete_events`, CLI option `8` | PASS |
| Task 5 verification | Back up stopped DB, restore to a separate file, check record | Restored record matches | `backup.sh` + `restore.sh` produce separate file; `EV101` / `Python Workshop` present; original DB unchanged | `test_backup_retention_and_restore_scripts`, `test_backup_and_restore_to_separate_file` | PASS |
| Cancellation (MVP) | Cancel registered participant (incl. checked-in) | Place freed, registration & check-in removed, data consistent | `status="cancelled"`, `available_places` +1, check-in count reduced, subsequent new registration succeeds | `test_cancel_registration_frees_slot_and_updates_checkin` | PASS |
| Safe update/delete | Capacity reduced below registrations; delete with registrations | Rejected; records protected | Both return `status="rejected"` and original data remains unchanged; delete succeeds after cancelling all registrations | `test_search_update_delete_events` | PASS |
| Reports & export | Attendance summary (one/all), CSV export | Correct counts and valid CSV | Correct registered/checked-in/no-shows/totals; CSV header + rows match expected values | `test_attendance_summary_and_list_report`, `test_csv_export`, CLI option `13` | PASS |
| Seed and reset | Load seed twice; `--reset` with `n` vs `--yes` | Non-destructive default; confirmed reset affects only target DB | Second seed adds 0 new events; declined reset keeps custom event; confirmed reset restores fictional set | `test_seed_and_idempotency`, `test_seed_reset_restores_clean_fictional_state`, `test_seed_cli_reset_confirmation_protects_data` | PASS |
| Linux run script | Run `run.sh` from a different working directory with no `data/` dir yet | App starts, creates `data/`, runs workflow | Exit code 0, `Event created; 2 places` in output, `data/events.db` created inside project root | `test_run_sh_from_other_directory_in_isolated_copy` | PASS |
| Backup retention & errors | 7 backups in a row; backup of missing DB | Only 5 newest kept; missing DB exits non-zero with message | Exactly 5 `events_*.db` files remain; missing DB exits 1 and writes `Error:` to stderr | `test_backup_retention_and_restore_scripts` | PASS |
| Availability semantics | 2 registered on cap 2, 1 checked in | 0 places available (check-in does not free capacity) | `available_places == 0` | `test_available_places_tracks_registrations_not_checkins` | PASS |
| Database integrity | Orphan FK insert attempted directly | Rejected by SQLite | Raises `sqlite3.IntegrityError` and rolls back | `test_foreign_keys_enforced` | PASS |

## 4. Bugs Fixed and Verified by Regression Tests

The following defects present in the initial codebase are covered by regression tests and now pass:

1. `python src/main.py` and `scripts/run.sh` failing with `ModuleNotFoundError: No module named 'src'` → fixed via `-m src.main` and script path/import handling; tested.
2. Startup crash (`sqlite3.OperationalError`) when `data/` directory missing → repository auto-creates parent directories; tested from empty temp working directory.
3. Blank name in check-in confirmation → check-in message uses participant ID and live count per spec and retrieves real name for `participant_name`; tested.
4. `get_available_places` subtracting check-ins instead of registrations → now subtracts active registrations; tested.
5. Rejected registrations inserting new participant rows before capacity check → all checks happen inside one write transaction before any `INSERT`; tested.
6. Missing cancel, search, update, delete, summary, CSV export, logging, seed, restore script, README, and docs → implemented and tested.

## 5. Limitations and Lab Notes

- Shell scripts were verified through Git Bash on Windows. For final submission evidence (`Requirement.docx` Phase 4/5, Day 16), also run `bash scripts/run.sh`, `bash scripts/backup.sh`, and `bash scripts/restore.sh` on the faculty-approved Linux lab or WSL environment and capture screenshots/terminal logs.
- Concurrency correctness is designed with `BEGIN IMMEDIATE` write transactions; automated tests exercise sequential transactional atomicity and rollback paths, not multi-process stress benchmarks.
