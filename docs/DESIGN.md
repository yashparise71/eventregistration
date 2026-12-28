# System Design Document

## 1. Architecture Overview

Layered architecture following the required flow: **menu → service → repository → SQLite**.

```
+---------------------------+
| Terminal Menu (main.py)   |  Prompts, choice dispatch, user-friendly output,
|                           |  logging, top-level error handling (no repo SQL here)
+-------------+-------------+
              |
              v
+---------------------------+
| Services (services.py)    |  Business rules, validation orchestration,
|                           |  status/message dictionaries, CSV reports,
|                           |  backup/restore coordination, seed workflows
+-------------+-------------+
              |
              v
+---------------------------+
| Repository (repository.py)|  SQLite schema, parameterized queries,
|                           |  FK pragma, atomic write transactions,
|                           |  SQLite online backup/restore API
+-------------+-------------+
              |
              v
+---------------------------+         +---------------------------+
| SQLite file (data/*.db)   |         | Domain Models (models.py) |
| events, participants,     |<------->| Event, Participant,       |
| registrations, checkins   |  used   | Registration, CheckIn     |
+---------------------------+  by all | Validation & encapsulation|
                                      +---------------------------+
```

### Module Responsibilities

| Module | Responsibility | Depends On |
|---|---|---|
| `src/main.py` | Renders menu, collects user input, formats output, configures rotating file logging, catches `ValueError`/`Exception`/`EOFError` cleanly. Never executes SQL. | `src.services` |
| `src/services.py` | Enforces business workflows, converts domain outcomes into `{"status", "message", ...}` dictionaries, formats CSV exports, coordinates backup/restore and summaries. | `src.repository`, `src.models` |
| `src/repository.py` | Creates schema and directories, runs parameterized SQL, manages connections and `BEGIN IMMEDIATE` write transactions, performs atomic domain operations and SQLite backups. | `sqlite3`, `src.models` |
| `src/models.py` | Domain objects and invariants (`Event`, `Participant`, `Registration`, `CheckIn`). Raises `ValueError` for invalid values. | None (pure Python) |
| `src/seed.py` | Loads fictional records from `data/seed.json` through `Services`/`Repository`; handles confirmed reset. | `src.services`, `src.repository` |

## 2. Object-Oriented Design

### Class Diagram

```
+--------------------------+        1                      *       +----------------------+
| Event                    |<-------------------------------------| Registration         |
|--------------------------|          (event: Event)               |----------------------|
| - _event_id: str (ro)    |                                      | - _event: Event (ro)   |
| - _title: str            |        +----------------------+       | - _participant: Part.  |
| - _capacity: int         |        | Participant          |<------+   (ro)                 |
|--------------------------|        |----------------------| 1  * +----------------------+
| + event_id (property)    |        | - _participant_id ro |
| + title (property/setter)|        | - _name (property)   |       +----------------------+
| + capacity (property/set)|        | + participant_id ro  |       | CheckIn              |
| + __repr__()             |        | + name (property/set)|<------| - _event: Event (ro) |
+--------------------------+        | + __repr__()         |  * 1  | - _participant (ro)  |
                                    +----------------------+       +----------------------+
```

### Class Responsibilities and OOP Principles

- **`Event`**: Owns an immutable `event_id` (no setter), validated `title`, and validated `capacity`. Setters prevent assigning invalid values after construction.
- **`Participant`**: Owns immutable `participant_id` and validated `name`.
- **`Registration`**: **Composition** of an `Event` and a `Participant`; constructor verifies types with `isinstance` so invalid references cannot be represented.
- **`CheckIn`**: **Composition** of an `Event` and a `Participant`; represents a check-in record.
- **Encapsulation**: Internal fields prefixed with `_` (`_event_id`, `_title`, etc.) are exposed through Python `@property` getters; mutable fields use validating setters; IDs are read-only after creation to protect relational identity.
- **Exception-based domain validation**: Constructors and setters raise `ValueError` with descriptive messages; the service layer catches them and returns structured rejection responses rather than crashing.

## 3. Entity-Relationship Model

```
+------------------+          +-----------------------+          +-------------------+
| events           |          | registrations         |          | participants      |
|------------------|          |-----------------------|          |-------------------|
| PK event_id (T)  |1        *| PK,FK event_id (T)    |*        1| PK participant_id |
|    title (T)     |----------| PK,FK participant_id  |----------|    name (T)       |
|    capacity (I)  |          +-----------------------+          +-------------------+
+------------------+                    1                                  | 1
       |                                |                                  |
       |                                | 1                                |
       |          +---------------------+----------------------------------+
       |          |                                                       |
       |          v                                                       v
       |          +------------------------+          (a check-in is only created for
       +-->| checkins               |<--------- an existing registration via atomic
           |------------------------|           business logic and FK constraints)
           | PK,FK event_id         |
           | PK,FK participant_id   |
           +------------------------+
```

- `events` 1—* `registrations` *—1 `participants`.
- `checkins` shares primary key `(event_id, participant_id)` and has foreign keys to both `events` and `participants` with `PRAGMA foreign_keys = ON` on every connection.
- `registrations` and `checkins` intentionally omit `ON DELETE CASCADE`: deletion safety is enforced explicitly in code (`delete_event` refuses when registrations exist, `cancel_registration` explicitly removes associated check-ins inside one transaction).

## 4. Transaction and Concurrency Design

`Repository._conn(write=False)` context manager:
- Opens a connection with `timeout=30` and immediately executes `PRAGMA foreign_keys = ON`.
- For **writes** (`write=True`):
  - Disables implicit legacy isolation handling (`isolation_level = None`) and issues `BEGIN IMMEDIATE` to acquire the SQLite write lock **before** performing checks.
  - Executes the yield block; runs `COMMIT` on normal completion (including `return True`/`return False` early-return paths — note: context manager `__exit__`/generator `yield` resumes and commits after the block finishes).
  - Runs `ROLLBACK` on any exception and re-raises.
- Always closes the connection in `finally` (prevents Windows file-lock errors and leaks).

### Why `BEGIN IMMEDIATE` matters for registration
Capacity check (`COUNT(*) < capacity`) and insertion must not race with another registration. `BEGIN IMMEDIATE` serializes writers so two concurrent processes cannot both observe the last open slot and overbook the event. It also guarantees that a `False` (refused) result exits having executed **zero** write statements, so no partial participant row can remain.

### Flow: Register participant
1. `Services.register_participant` → load `Event`; if `None`, return `status="error"` (`not found`).
2. Construct `Participant` and `Registration` models (validates non-blank ID and name).
3. `Repository.register_participant` (`BEGIN IMMEDIATE`):
   - Verify event exists (`ValueError` if missing).
   - Check duplicate registration → `return False` (commits nothing).
   - Check `COUNT(registrations) >= capacity` → `return False` (commits nothing).
   - `INSERT OR IGNORE` participant (if new), then `INSERT` registration.
   - `COMMIT` → `return True`.
4. Service computes `available = capacity - registered_count` and formats `"Registration confirmed; ..."`.

## 5. Key Business Decisions

| Topic | Decision | Rationale |
|---|---|---|
| Available places | `max(capacity - registered_count, 0)` | Matches `Requirement.docx` expected result (`capacity 2`, 1 registration → `1 place remains`). Check-ins measure attendance, not reservations. |
| Cancel semantics | Deletes registration and matching check-in atomically | Prevents orphan check-ins and keeps capacity, roster, and attendance numbers consistent. |
| Delete protection | Refuses deleting an event while registrations exist | Satisfies "protect related records from unsafe deletion". |
| Backup API | `sqlite3.Connection.backup()` for Python backup/restore | Consistent point-in-time snapshot even with open connections; safe on Windows without file-lock conflicts. |
| Shell backup | `cp` on a stopped DB with timestamped names and mtime retention of 5 | Matches `Requirement.docx` ("back up a stopped database") and is dependency-free on Linux/WSL/Git Bash. |

## 6. Logging and Error Handling Design

- `logging` logger `event_app` configured in `src/main.py` with `RotatingFileHandler` (`logs/app.log`, `maxBytes=1_000_000`, `backupCount=3`, UTF-8).
- Logs: application start/exit, event creation, registration/check-in/cancellation outcomes, deletions, backups/restores, rejections (warning), and full stack traces for unexpected exceptions (`logger.exception`).
- Menu loop wraps each command in `try/except Exception` to print `Error: ...` and continue; `EOFError`/`KeyboardInterrupt` raise internal `_ExitApp` to print `Goodbye!` and exit with code 0.
- Domain/services return status strings:
  - `"confirmed"`, `"checked_in"`, `"cancelled"`, `"ok"` → success messages printed as-is (matching spec text verbatim).
  - `"rejected"` → printed with `Rejected:` prefix (rule violations, invalid inputs, duplicates, capacity full).
  - `"error"` → printed with `Error:` prefix (missing resources with `not found`, I/O failures).

## 7. Scripts and Operational Design

- All scripts resolve `SCRIPT_DIR` and `ROOT_DIR` and `cd "$ROOT_DIR"` so they work regardless of caller working directory.
- `scripts/run.sh` creates `data/` and `logs/`, probes interpreter candidates (`.venv` Linux layout, `.venv` Windows `Scripts` layout, `python3`, `python`, or `$PYTHON_BIN`) by actually executing `import sqlite3` (avoiding broken Windows Store `python3.exe` aliases), and runs `"$PYTHON_BIN" -m src.main`.
- `scripts/backup.sh` checks DB existence/non-emptiness (exits 1 with message on failure), writes `backups/events_<timestamp>.db` (adds `_N` suffix on same-second collision), then removes older files so the newest 5 remain.
- `scripts/restore.sh` validates arguments and backup file, restores to a separate `data/restored_events.db` by default (or user-supplied target), and never overwrites the live DB unless explicitly instructed.
