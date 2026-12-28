# User Guide and Runbook

This guide shows how to operate the **Event Registration and Check-in System** from a terminal on Windows PowerShell, Linux, WSL, or Git Bash.

## 1. Starting and Stopping

From the project root:

- **Windows PowerShell**
  ```powershell
  python -m src.main
  ```
  (With a virtual environment not activated, use `.\.venv\Scripts\python.exe -m src.main`.)
- **Linux / WSL / Git Bash**
  ```bash
  bash scripts/run.sh
  ```

- **Stop safely:** choose `6` (or `0`) and press Enter → prints `Goodbye!`. Pressing Ctrl+C or sending EOF also exits cleanly without a traceback.
- **Where data is stored:** SQLite file `data/events.db` (created automatically on first start). Your data stays on disk when you exit and reappear when you restart.

## 2. Understanding Status Messages

- **Success messages** print directly, e.g. `Event created; 2 places ...`, `Registration confirmed; 1 place remains`, `P101 checked in; attendance 1`.
- **`Rejected: ...`** means a business rule or validation refused the action; **no partial data was saved**.
- **`Error: ... not found`** means the event ID you typed does not exist; the app keeps running.

**Rule of thumb — places vs attendance:**
- *Available places* depend on **registrations**: `capacity - registered`. Registering uses a place; cancelling frees a place.
- *Attendance* counts **check-ins**. Checking in confirms that an already-registered person arrived — it does not change how many places remain.

## 3. Menu Reference with Examples

### Option 1 — Create Event
Prompts: event ID, title, capacity.
- Example: `EV101`, `Python Workshop`, `2` → `Event created; 2 places (EV101 - Python Workshop)`
- Refused (`Rejected:`): blank ID, blank title, non-integer capacity, capacity `<= 0`, or an ID that already exists.

### Option 2 — Register Participant
Prompts: event ID, participant ID, participant name.
- First registration on a capacity-2 event: `Registration confirmed; 1 place remains`
- Same participant again: `Rejected: Registration refused: duplicate registration for participant P101`
- Event already full: `Rejected: Registration refused: capacity reached`
- Unknown event ID: `Error: Event ... not found`

### Option 3 — Check In Participant
Prompts: event ID, participant ID.
- Registered participant: `P101 checked in; attendance 1`
- Not registered yet: `Rejected: Check-in failed: participant ... is not registered ...`
- Already checked in: `Rejected: Check-in failed: participant ... already checked in`

### Option 4 — List Attendees
Shows every **registered** participant with `[x]` if checked in and `[ ]` if not yet checked in, followed by a summary line.

Example output:
```text
--- Attendees for Python Workshop (EV101) ---
  [x] P101: Alice
  [ ] P201: Bob
Registered: 2 | Attendance: 1 / 2 | Available places: 0
```

### Option 5 — Available Places
Shows remaining unregistered capacity, total capacity, and current registrations, e.g.:
`Available places for EV101: 0 (capacity 2, registered 2)`

### Option 7 — Cancel Registration
Prompts: event ID, participant ID.
- Removes the registration and any check-in for that person in one transaction and frees one place.
- Example: `Registration cancelled for P101; 1 place remains`

### Option 8 — Search Event
- Type an exact ID (`EV101`) to see capacity, registrations, and available places.
- Or type a title/ID keyword (e.g. `python`, case-insensitive) to list matching events.
- No match: `Not found: no event matching '...'`

### Option 9 — List All Events
Lists all saved events sorted by ID with capacity and available places.

### Option 10 — Update Event
Prompts for event ID, then new title and new capacity. Press **Enter** on a field to keep its current value.
- Capacity cannot be set below the current number of registered participants.
- Example: changing title to `Advanced Python` and capacity to `3` → `Event updated: EV101 - Advanced Python (capacity 3)`

### Option 11 — Delete Event
- Deletes an event **only if it has no registrations** (protects related participant records).
- If registrations exist, you see `Rejected: Cannot delete event ... Cancel registrations first.` Cancel them with option `7` and try again.

### Option 12 — Attendance Summary
- Enter an **event ID** for a single-event breakdown (capacity, registered, checked in, no-shows, available places).
- Press **Enter** (blank ID) for every event plus overall totals.

### Option 13 — Export Attendees to CSV
Exports the event roster to CSV.
- Press **Enter** at the path prompt to use `exports/attendees_<event_id>.csv` (folder auto-created).
- Columns: `event_id,event_title,participant_id,name,checked_in` (`checked_in` is `yes` or `no`).

### Option 14 — Backup Database
- Press **Enter** for a timestamped file like `backups/events_20261228_153000.db`, or type a custom path.
- Uses SQLite's safe backup API (also safe while the app is open).

### Option 15 — Restore Database
- Enter the **backup file path** to restore from.
- Enter a **target database path** or press **Enter** for `data/restored_events.db` (**separate file — does not touch your live database**).
- To verify a restore to `data/restored_events.db` in PowerShell:
  ```powershell
  python -c "from src.services import Services; from src.repository import Repository; s = Services(Repository(db_path='data/restored_events.db')); print(s.get_attendance_summary())"
  ```
- To use a restored file as your main database, stop the app and copy it over `data/events.db`:
  ```powershell
  Copy-Item data\restored_events.db data\events.db -Force
  ```

## 4. Backup and Restore Runbook (Shell Scripts — Linux / WSL / Git Bash)

1. **Back up a stopped database** (exit the app first with `6`):
   ```bash
   bash scripts/backup.sh
   ```
   - Saves `backups/events_YYYYMMDD_HHMMSS.db`.
   - Keeps only the **latest 5** backups and deletes older ones.
   - If `data/events.db` is missing/empty, prints `Error: database file not found...` and exits with status 1.
2. **Restore to a separate file** and check the record:
   ```bash
   bash scripts/restore.sh backups/<your_backup_file>.db
   ```
   - Restores to `data/restored_events.db` by default, leaving `data/events.db` untouched.
   - Or specify a target: `bash scripts/restore.sh <backup_file> data/my_restored_copy.db`.
   - Check records in the restored file:
     ```bash
     python -c "from src.repository import Repository; print([(e.event_id, e.title) for e in Repository(db_path='data/restored_events.db').list_events()])"
     ```

## 5. Fictional Seed Data and Reset Runbook

The seed file `data/seed.json` contains **fictional data only** and is safe for classroom demonstrations.

- **Load fictional demo data** (non-destructive — skips IDs already present):
  ```bash
  python -m src.seed
  ```
  Creates events `EV201` (capacity 20), `EV202` (capacity 2), `EV203` (capacity 30), participants `P201`–`P203`, sample registrations, and one check-in. `EV101` is intentionally left unused for your own demo.

- **Reset the database to fictional seed data:**
  ```bash
  python -m src.seed --reset
  ```
  - Prints a **warning** naming the exact database file that will be affected (`data/events.db` by default, or the file passed via `--db`).
  - Asks you to type `yes`. Anything else (or EOF) cancels and leaves the database **unchanged**.
  - Use `--yes` to skip the prompt only in automated lab scripts:
    `python -m src.seed --db data/events.db --reset --yes`

> Only the target database file passed via `--db` is modified. Other `.db` files on your machine are never touched.

## 6. Instructor Demonstration Script (5–7 Minute Walkthrough)

Recommended clean start: back up `data/events.db` if needed, then run `python -m src.seed --reset --yes` (or delete `data/events.db` for a blank demo).

1. **Setup & Create (FR-01/02):** Run `python -m src.main`. Choose `1` → `EV101`, `Python Workshop`, `2`. Show `Event created; 2 places`.
2. **Validation & Duplicate ID:** Try creating `EV101` again → `Rejected: Event ID EV101 already exists`. Try blank event ID → `Rejected`.
3. **Main registration workflow:** Option `2` → `EV101`, `P101`, `Alice` → `Registration confirmed; 1 place remains`.
4. **Duplicate rule & unchanged data:** Option `2` again for `P101` → `Rejected`. Show option `4` list: still just `P101`.
5. **Capacity enforcement & cancel:** Register `P201` (`Bob`) → succeeds (0 places left). Register `P301` (`Charlie`) → `Rejected` (capacity). Option `7` cancel `P201` → frees 1 place.
6. **Check-in & attendance:** Option `3` → `EV101`, `P101` → `P101 checked in; attendance 1`. Option `4` shows `[x] P101` and `Attendance: 1 / ...`. Option `12` shows summary.
7. **Search / Update / Export:** Option `8` search `EV101`; option `13` export CSV and open the file path shown.
8. **Persistence proof:** Option `6` exit. Run `python -m src.main` again → option `4` for `EV101` shows saved records.
9. **Missing ID resilience:** Option `2` with `UNKNOWN-999` → `Error: Event UNKNOWN-999 not found`, menu still works. Exit with `6`.
10. **Backup/restore proof:** Option `14` (default backup) → Option `15` restore that file into `data/restored_events.db` (default) → run the verification one-liner above to show matching records.
11. **Run automated evidence:** `python -m unittest discover -s tests` → `Ran 39 tests ... OK`.

## 7. Common Problems and Fixes

- **`No module named 'src'`**: You are not in the project root (or used an unsupported invocation). `cd` into the repo folder and run `python -m src.main`.
- **PowerShell refuses to run `Activate.ps1`**: Run `Set-ExecutionPolicy -Scope Process Bypass` or invoke `.\.venv\Scripts\python.exe -m src.main` directly.
- **`bash: command not found` on Windows**: Use PowerShell commands, the built-in menu backup/restore options (`14`/`15`), or install/use Git Bash or WSL.
- **Forgot to back up before `--reset`?** If you made backups in `backups/` (option `14` or `backup.sh`), restore the latest one via option `15` into `data/restored_events.db` and verify it.
- **Inspecting logs**: Open `logs/app.log` in any text editor for timestamped records of actions, rejections, and errors.
