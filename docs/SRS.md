# Software Requirements Specification (SRS)

**Project:** Project 13 — Event Registration and Check-in System  
**Source:** Derived from `Requirement.docx`  
**Technology:** Python 3 CLI + SQLite (`sqlite3`), Python standard library only

## 1. Problem Statement and Objective

Event organizers need a simple, reliable terminal application to create events with a fixed capacity, register participants without overbooking or duplicates, cancel registrations, record check-ins, list attendees, and view attendance and availability summaries. Records must persist across application restarts, and operators must be able to back up and restore the database safely.

The system uses **fictional data only**.

## 2. Scope

### In scope (MVP and required workflows)
- Create, read (get by ID), search (ID or title keyword), list, update, and delete events.
- Register and cancel participants for events.
- Enforce event capacity and reject duplicate registrations atomically.
- Check in registered participants once per event.
- List attendees with check-in markers; show attendance summaries per event and overall.
- Export an event's attendee roster to CSV.
- Input validation and clear, non-crashing error messages.
- Persistence in SQLite with relational tables, primary keys, and foreign keys.
- Database backup and restore (CLI, Python API, and shell scripts).
- Fictional seed data with safe reset and warning.
- Logging to a rotating log file and error handling.
- Linux/WSL run, backup, and restore scripts; README and `docs/` guides.
- Automated unit and integration tests.

### Out of scope
- Multi-user network server, web UI, or GUI.
- Authentication, roles/permissions, or personal/sensitive real-world data.
- Payment processing or ticket PDF generation.
- Cloud-hosted database (optional deployment is covered as an operational plan in `TEAM_PROCESS.md`).

## 3. Users and User Stories

Primary users: **Event organizer / registration desk operator** (operates the terminal menu).

At least ten user stories (12 provided, matching `Requirement.docx` Day 01/02 requirements):

| ID | User Story | Acceptance Criteria |
|---|---|---|
| US-01 | As an organizer, I want to create an event with an ID, title, and capacity so that participants can register. | Valid input `EV101`, `Python Workshop`, `2` creates the event and prints `Event created; 2 places ...`. |
| US-02 | As an organizer, I want invalid event data rejected so that bad records never enter the database. | Blank/whitespace ID, blank title, or non-integer/zero/negative capacity is refused with a clear `Rejected:` message and no DB change. |
| US-03 | As an organizer, I want duplicate event IDs rejected so that each event is uniquely identifiable. | Creating an existing event ID prints `Rejected:` and leaves the original event unchanged. |
| US-04 | As an organizer, I want to find and list events so that I can review them. | Searching `EV101` displays the event, capacity, and places; listing shows all saved events; unknown search reports not found. |
| US-05 | As an organizer, I want to update an event's title or capacity safely so that details stay accurate. | Valid edits persist; missing ID returns not found; capacity cannot be set below current registrations. |
| US-06 | As an organizer, I want to delete events without losing related data so that records stay consistent. | Event with zero registrations can be deleted; event with registrations is refused with a protective message; event remains intact. |
| US-07 | As a participant, I want to register for an event with free places so that my place is reserved. | For capacity 2, first registration `P101` returns `confirmed` with message `Registration confirmed; 1 place remains`. |
| US-08 | As an organizer, I want registration refused when full or duplicated so that the capacity rule holds and data is unchanged. | Registering `P101` twice is rejected; third registration on capacity 2 is rejected; rejected new participant is NOT saved in `participants`. |
| US-09 | As an organizer, I want to cancel a registration so that a withdrawn participant's place becomes available. | Cancel removes the registration (and its check-in) atomically and increases available places by 1; cancelling an unregistered person is rejected. |
| US-10 | As an organizer, I want to check in registered participants once per event so that attendance is tracked accurately. | `EV101`, `P101` (registered) prints `P101 checked in; attendance 1`; unregistered or repeat check-in is rejected. |
| US-11 | As an organizer, I want to list attendees and view attendance summaries so that I can run the event. | Attendee list shows all registered participants with check-in status, capacity, registered count, and attendance; summary shows registered, checked in, no-shows, and available places. |
| US-12 | As an operator, I want persistence, backup, restore, and safe seed/reset so that data survives restarts and can be recovered. | Records remain after app restart; backup restores matching records to a separate file; seed reset warns and affects only the target DB. |

Additional cross-cutting story: As an operator, I want missing IDs like `UNKNOWN-999` and unexpected input to show clear errors without crashing so that a live registration desk session is not interrupted.

## 4. Functional Requirements

| ID | Requirement | Implementation Location |
|---|---|---|
| FR-01 | Menu-driven CLI with numbered options, prompts, and Exit (`6` or `0`). | `src/main.py` (`run_menu`, `main`) |
| FR-02 | Validate `event_id` and `title` as non-blank strings and `capacity` as an integer `> 0` (booleans and non-integers rejected). | `src/models.py` (`Event`) |
| FR-03 | Validate `participant_id` and `name` as non-blank strings. | `src/models.py` (`Participant`) |
| FR-04 | Enforce unique primary keys on `events.event_id` and `participants.participant_id`; duplicate event creation raises/prints refusal. | `src/repository.py`, `src/services.py` |
| FR-05 | Retrieve an event by ID, list all events, and search events by ID or case-insensitive title/ID substring. | `Repository.get_event`, `list_events`, `search_events`, `Services.get_event_details`, `search_events` |
| FR-06 | Update event title and/or capacity; refuse missing event, invalid values, or capacity below current active registrations. | `Repository.update_event`, `Services.update_event` |
| FR-07 | Delete an event only when it has no registrations (safe deletion of related records); report not found for missing IDs. | `Repository.delete_event`, `Services.delete_event` |
| FR-08 | Register a participant atomically: refuse if event missing, participant invalid, capacity reached, or duplicate `(event_id, participant_id)` registration. Failed attempts make zero database writes. | `Services.register_participant`, `Repository.register_participant` |
| FR-09 | Compute available places as `max(capacity - active_registrations, 0)`. Report `Registration confirmed; N place(s) remain(s)` on success. | `Services.get_available_places`, `register_participant` |
| FR-10 | Cancel a registration atomically: remove the registration and any check-in for that participant/event; refuse if not registered. | `Services.cancel_registration`, `Repository.cancel_registration` |
| FR-11 | Check in only a registered participant and only once per event. Return `P101 checked in; attendance N` where `N` is the event's check-in count. | `Services.check_in`, `Repository.check_in` |
| FR-12 | List attendees (registered participants) with per-person checked-in status plus registered count, check-in count, capacity, and available places. | `Services.list_attendees`, `Repository.get_attendees`, `get_checked_in_ids` |
| FR-13 | Show attendance summary (capacity, registered, checked in, no-shows, available places) for one event or all events with totals. | `Services.get_attendance_summary` |
| FR-14 | Export event attendees to a UTF-8 CSV file with headers `event_id,event_title,participant_id,name,checked_in`. | `Services.export_attendees_csv` |
| FR-15 | Persist all records in SQLite (`data/events.db` by default) with tables `events`, `participants`, `registrations`, `checkins`, primary keys, foreign keys (`PRAGMA foreign_keys = ON`), and parameterized queries. | `src/repository.py` |
| FR-16 | Auto-create parent directories for database, backup, restore, export, and log paths so fresh clones do not fail with `OperationalError`. | `src/repository.py`, `src/services.py`, `src/main.py` |
| FR-17 | Back up the database to a file and restore a backup into the current or a separate target database; retain the newest 5 backups in `scripts/backup.sh`. | `Repository.backup`, `restore`; `Services.backup_database`, `restore_database`; `scripts/backup.sh`, `scripts/restore.sh` |
| FR-18 | Provide fictional seed data (`data/seed.json`) and a loader (`python -m src.seed`) with non-destructive default behavior and confirmed `--reset` warning affecting only the target DB. | `src/seed.py`, `data/seed.json` |
| FR-19 | Provide Linux/WSL run, backup, and restore scripts that work from any working directory and print useful errors on failure. | `scripts/run.sh`, `scripts/backup.sh`, `scripts/restore.sh` |
| FR-20 | Log application actions, rejections, and exceptions to `logs/app.log` (rotating) and handle menu-level exceptions without crashing. | `src/main.py` |

## 5. Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-01 | **Reliability / ACID:** Multi-step writes (registration, cancellation, event update/delete) run in atomic `BEGIN IMMEDIATE` transactions with rollback on error; failed business rules perform no partial writes. |
| NFR-02 | **Usability:** Plain numbered prompts, explicit success/rejection messages, `not found` messages for unknown IDs, clean handling of EOF/Ctrl+C without tracebacks. |
| NFR-03 | **Maintainability / OOP:** Separation of concerns across menu (`main.py`), business rules (`services.py`), persistence (`repository.py`), and domain objects (`models.py`); composition of `Event` and `Participant` in `Registration`/`CheckIn`; encapsulation via read-only IDs and validated property setters. |
| NFR-04 | **Security / Data integrity:** Parameterized SQL queries everywhere; `PRAGMA foreign_keys = ON`; no hard-coded secrets; fictional data only. |
| NFR-05 | **Portability:** Standard-library-only Python running on Windows PowerShell, Linux, macOS, WSL, and Git Bash; tests skip bash-dependent cases only when bash is absent. |
| NFR-06 | **Observability:** Timestamped rotating log file (`logs/app.log`, 1 MB limit, 3 backups) recording lifecycle, actions, and stack traces for unexpected errors. |
| NFR-07 | **Testability:** Automated `unittest` suite runnable via `python -m unittest discover -s tests`, using isolated temporary databases. |

## 6. Data Dictionary

Database file default: `data/events.db` (excluded from Git).

### Table `events`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `event_id` | TEXT | PRIMARY KEY, NOT NULL | Unique event identifier (trimmed non-empty string, e.g. `EV101`) |
| `title` | TEXT | NOT NULL | Event title (non-empty string) |
| `capacity` | INTEGER | NOT NULL, CHECK (`capacity > 0`) | Maximum number of active registrations |

### Table `participants`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `participant_id` | TEXT | PRIMARY KEY, NOT NULL | Unique participant identifier (e.g. `P101`) |
| `name` | TEXT | NOT NULL | Participant display name (non-empty string) |

### Table `registrations`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `event_id` | TEXT | NOT NULL, FOREIGN KEY → `events(event_id)` | Event being registered for |
| `participant_id` | TEXT | NOT NULL, FOREIGN KEY → `participants(participant_id)` | Registered participant |
| *(composite PK)* | — | PRIMARY KEY (`event_id`, `participant_id`) | Prevents duplicate registration at DB level |

### Table `checkins`
| Column | Type | Constraints | Description |
|---|---|---|---|
| `event_id` | TEXT | NOT NULL, FOREIGN KEY → `events(event_id)` | Event checked into |
| `participant_id` | TEXT | NOT NULL, FOREIGN KEY → `participants(participant_id)` | Checked-in participant |
| *(composite PK)* | — | PRIMARY KEY (`event_id`, `participant_id`) | Prevents duplicate check-in at DB level |

## 7. Business Rules and Assumptions

1. **Capacity rule:** Active registrations (rows in `registrations`) determine capacity usage, not check-ins. Checking in does not consume an extra place or free a place. Available places = `capacity - registered_count` (floored at 0).
2. **Duplicate rule:** A participant may have at most one registration per event and at most one check-in per event.
3. **Atomicity rule:** A refused registration (full or duplicate or invalid) changes nothing in any table — including not inserting a new `participants` row.
4. **Cancellation rule:** Cancelling a registration removes both its `registrations` row and any matching `checkins` row in one transaction, keeping attendance consistent and restoring one available place. *(Documented assumption: a cancelled participant is no longer attending.)*
5. **Safe deletion rule:** Deleting an event with existing registrations is refused to protect related records; cancel existing registrations first.
6. **Capacity edit rule:** Event capacity may be reduced only to a value `>=` current active registrations and `> 0`.
7. **Check-in message rule:** Confirmation message is `<participant_id> checked in; attendance <count>`; participant name is looked up from stored data where available and returned in `participant_name`.
8. **Missing ID rule:** Missing IDs such as `UNKNOWN-999` return status `error` with message containing `not found` and never raise an unhandled exception in the CLI.
9. **Backup rule:** `backup.sh` file-copy backup assumes the app is stopped (per project plan). Python/CLI backup uses SQLite's online backup API. Restore defaults to a separate file so live data is not overwritten accidentally.
