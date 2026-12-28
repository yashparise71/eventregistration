# Team Process, Contribution Log, and Deployment Runbook

This document captures the process, branching, review, documentation, and deployment requirements from `Requirement.docx` that are operational/project-management artifacts rather than application code. Fill in names and PR links as your team executes the plan. (No git history has been fabricated — branches and PRs should be created by the actual student owners.)

## 1. Team Roles and Branch Ownership

Each student owns their task branch; reviewer is the next numbered student (Student 5 is reviewed by Student 1).

| Student | Role / Focus | Branches in `Requirement.docx` | Reviewer | PR / Evidence Link (fill in) |
|---|---|---|---|---|
| Student 1 | Foundation, menu integration, docs/demo lead | `build/project-foundation`, `feat/menu-integration` | Student 2 | `<paste PR URLs>` |
| Student 2 | Domain models, core registration workflow, unit tests | `feat/domain-models`, `feat/core-workflow` | Student 3 | `<paste PR URLs>` |
| Student 3 | SQLite repository, tests/fixtures/atomicity, persistence | `feat/sqlite-repository`, `test/data-and-rules` | Student 4 | `<paste PR URLs>` |
| Student 4 | Search, reports, CSV, report/check-in workflow | `feat/search-and-reports`, `feat/report-workflow` | Student 5 | `<paste PR URLs>` |
| Student 5 | Linux ops, scripts, logs, backup/restore, deployment | `ops/linux-run-backup`, `ops/run-and-logs` | Student 1 | `<paste PR URLs>` |

Current implementation status against these tasks (all implemented in the codebase):
- Task 1 (Foundation): folders, `.gitignore`, `README.md`, menu skeleton, primary record prompts + validation — **done**.
- Task 2 (Models): `Event`, `Participant`, `Registration`, `CheckIn` with identifier/value validation and documented responsibilities — **done**.
- Task 3 (Repository): SQLite tables with PKs/FKs, parameterized queries, create/read methods, persistence across restart — **done**.
- Task 4 (Search/Reports): search/list flow, reports, attendance summary, CSV export — **done**.
- Task 5 (Ops/Linux/backup): `run.sh`, `backup.sh`, `restore.sh`, setup notes, logging/error handling — **done**.
- Phase 3 workflows: `register_participant`, `check_in`, reports, menu integration, cancel, atomic transactions — **done**.

## 2. Merge Order and Branch Rules

1. Create `build/project-foundation` from `main` and merge **Task 1 first**.
2. Create `feat/domain-models` (Task 2) and `feat/sqlite-repository` (Task 3) **after** foundation merges; agree on repository/model interfaces before merging both.
3. Merge Task 4 (`feat/search-and-reports` / report workflows) **after** model and repository changes are on `main`.
4. Merge Task 5 (`ops/linux-run-backup` / run and logs) **after** the integrated app runs.
5. After each merge: checkout `main`, `git pull`, rerun `python -m unittest discover -s tests`, then update your feature branch from latest `main`.
6. Resolve conflicts with the file owner; never merge with failing tests.

Suggested workflow commands (for the student owner of a branch):

```bash
git checkout main
git pull
git checkout -b <branch-name>
# ... make changes and run tests ...
python -m unittest discover -s tests
git add <specific changed files>
git commit -m "<concise description of change>"
git push -u origin <branch-name>
```

## 3. Pull Request Description Template

`Requirement.docx` requires each PR to describe changed files, test results, limitations, and reviewer:

```markdown
## What changed
- List of changed files and purpose

## Verification
- Command: `python -m unittest discover -s tests`
- Result: X tests passed (paste terminal summary or attach screenshot)
- Manual check performed: <e.g. EV101 / Python Workshop / 2 walkthrough>

## Limitations / assumptions
- e.g. cancel removes associated check-in; shell backup assumes stopped DB

## Reviewer
- @<next numbered student>
```

## 4. Contribution Log (Daily Evidence)

| Date | Student | Branch | Work Completed | Test Evidence | PR Merged (URL) |
|---|---|---|---|---|---|
| Day 01 | Student 1 | — | Kickoff, backlog, user stories draft | N/A | — |
| Day 01 | Student 2 | — | Model classes and business rules draft | N/A | — |
| Day 01 | Student 3 | — | ER sketch, table design, Git setup | `git --version` | — |
| Day 01 | Student 4 | — | `.gitignore`, project board, repo structure | `git status` | — |
| Day 01 | Student 5 | — | Python/Linux environment check, runbook notes | `python --version` | — |
| *(fill remaining days 2–20)* | | | | | |

## 5. Milestones and Gates Checklist

- **Day 10 gate:** Demonstrate `Event setup → registration → check-in → attendance summary` using `docs/USER_GUIDE.md` demo script; log any defects (currently 0 open critical defects; see `docs/TEST_REPORT.md`); freeze nonessential scope.
- **Day 11 gate:** Confirm every MVP item has an owner and passing test:
  - Create event (Student 1) — tested
  - Register/cancel participant (Student 2 / Student 1) — tested
  - Check in (Student 4) — tested
  - List attendees & attendance summary (Student 4 / Student 1) — tested
  - Enforce capacity & duplicates (Student 2 / Student 3) — tested
- **Day 12–14 evidence:**
  - Persistence check: create record → exit → restart → verify (`test_persistence_across_cli_restarts`).
  - Backup/restore proof: run backup, restore to a separate file, compare records (`test_backup_and_restore_to_separate_file` and shell script tests).
  - Test matrix: keep `docs/TEST_REPORT.md` updated with final run count on lab machine.

## 6. Deployment Plan and Lab Fallback (Days 16–18)

### Route A — Faculty-approved AWS / cloud sandbox (if approved and accessible)
- **Architecture choice:** Because this is an interactive terminal CLI backed by local SQLite, the simplest compliant cloud deployment is running the CLI inside an approved cloud Linux sandbox/VM (e.g., an EC2 instance or approved cloud workstation in your institution's sandbox account) via SSH — not a public web endpoint.
- **Least-privilege IAM:**
  - Use an IAM user/role scoped only to the specific sandbox instance actions and region required by faculty.
  - No wildcard `Action: "*"` / `Resource: "*"` policies; no IAM admin access.
  - Use IAM instance role / temporary credentials (`aws configure sso` or role attachment) instead of long-lived access keys on disk.
- **Network controls:**
  - Security group allows inbound SSH (port 22) **only from your lab/public IP `/32`**; no inbound `0.0.0.0/0` rules on application ports (none are needed for a local CLI).
  - Allow all outbound or restricted outbound HTTPS as required for package/OS updates only.
- **Cost controls:**
  - Use smallest approved instance type (e.g., `t2.micro`/`t3.micro` free-tier eligible if applicable), no extra EBS volume beyond 8 GiB gp3 root, no public Elastic IP kept after stop.
  - Set an AWS Budget alert (e.g., `$1` / `$5` threshold email alert) before creating resources.
  - Tag resources (`Project=EventRegistration`, `Owner=<student>`, `Expiry=<date>`).
  - **Teardown checklist after demo:** terminate instance, release any Elastic IP, delete snapshots/volumes not needed, verify EC2 console shows 0 running instances.
- **Smoke test on deployed target (Student 3 executes, Student 1 records):**
  ```bash
  git clone <repo-url> && cd event
  python3 -m venv .venv && source .venv/bin/activate
  chmod +x scripts/*.sh
  python -m unittest discover -s tests
  bash scripts/run.sh
  # Perform EV101 / Python Workshop / 2 -> register P101 -> check in -> attendance summary -> exit
  ```

### Route B — Approved Linux lab / WSL fallback (if cloud access is unavailable)
`Requirement.docx` explicitly allows: *"If cloud access is unavailable, run on an approved Linux lab and label the evidence accordingly."*

Run and label evidence clearly as **"Lab/WSL Fallback Evidence (Cloud not used)"**:

```bash
git clone <repo-url> && cd event
python3 --version
python3 -m venv .venv
source .venv/bin/activate
chmod +x scripts/*.sh

python -m unittest discover -s tests
bash scripts/run.sh
# Complete primary workflow, then exit with 6

bash scripts/backup.sh
bash scripts/restore.sh backups/<generated_file>.db data/restored_events.db
python -c "from src.repository import Repository; print([e.event_id for e in Repository(db_path='data/restored_events.db').list_events()])"
```

Save screenshots or terminal transcripts into your submission evidence folder (do not commit large binary logs or `*.db` files to Git).

## 7. Release Checklist (Day 15)

- [ ] All feature branches merged via reviewed PRs in required order.
- [ ] `python -m unittest discover -s tests` passes on a clean clone (`git clone` into a new folder).
- [ ] `.gitignore` excludes `*.db`, `.venv/`, `backups/`, `exports/`, `logs/`, `__pycache__/` and includes no secrets.
- [ ] `README.md` setup steps verified by a teammate on a fresh terminal.
- [ ] `docs/` contains SRS, design, test report, and user guide (all present in this repo).
- [ ] Release tag created by designated student (e.g., `git tag v1.0.0` and `git push origin v1.0.0`) once instructor review is complete.
