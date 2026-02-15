# Lexvia Operations — Full Pipeline

End-to-end automation: **Task Intake → Assignment → Execution → Logging → Reporting → HR Productivity**.

## Architecture

- **core/** — Shared exceptions, enums (`TaskSource`, `TaskStatus`).
- **intake/** — Module 1: file ingestion, schema detection (via `hr_dashboard_generator`), deduplication, insert into `tasks`.
- **pipeline/** — Module 2: assign task to analyst, status lifecycle (Pending → In Progress → Delivered → Non-workable), `assignments` table.
- **execution/** — Module 3: log task completion → `execution_logs` (task_id, analyst_id, completion_time); optionally set task Delivered.
- **day_end/** — Module 4: daily analyst logs → `day_end_logs` (billable / non_billable, minutes).
- **reporting/** — Module 5 & 6: client daily status report (ClientStatusReport.csv), monthly production aggregator (client/task/analyst totals, CSV).
- **hr/** — Module 7: productivity from `production_entries` + APT → minutes, utilization %; HRDashboard.csv.
- **api/** — Unified pipeline API routes (see below).

## Data Storage

- **SQLite or Postgres** (config: `database_url`). Tables: `tasks`, `assignments`, `execution_logs`, `day_end_logs`, `apt_config`, `analysts`, `clients`, `production_entries`, `report_runs`.

## API Endpoints (prefix: `/api/v1/pipeline`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/upload-intake` | Module 1 — Upload Excel/CSV; normalize, deduplicate, insert tasks. |
| POST | `/assign-task` | Module 2 — Assign task to analyst (body: `task_id`, `analyst_id`). |
| POST | `/update-status` | Module 2 — Set task status (body: `task_id`, `status`). |
| POST | `/log-execution` | Module 3 — Log completion (body: `task_id`, `analyst_id`, optional `completion_time`, `mark_delivered`). |
| POST | `/day-end-entry` | Module 4 — Create day-end log (body: `analyst_id`, `log_date`, `category`, `minutes`, etc.). |
| GET | `/day-end-entries` | Module 4 — List day-end entries (query: `analyst_id`, `log_date`, `from_date`, `to_date`). |
| GET | `/generate-status-report` | Module 5 — Daily status by client/status (query: `date`, `client_name`). |
| GET | `/generate-status-report/csv` | Module 5 — Download ClientStatusReport.csv. |
| GET | `/generate-monthly-report` | Module 6 — Monthly production data (query: `month`, `client_name`, `use_production_entries`). |
| GET | `/generate-monthly-report/csv` | Module 6 — Download monthly production CSV. |
| GET | `/generate-hr-dashboard` | Module 7 — Productivity list (volume, minutes, utilization %). |
| GET | `/generate-hr-dashboard/csv` | Module 7 — Download HRDashboard.csv. |
| GET | `/leaderboard` | Bonus — Analyst leaderboard by utilization % (query: `month`). |

## Automation Flow

```
Intake (upload files) → normalize → assign → execute → log → aggregate → report
```

All modules use the same database session; existing routers (`/tasks`, `/production`, `/reports`, `/apt`, etc.) remain available.

## Run

```bash
cd backend
uvicorn app.main:app --reload
```

API docs: `http://localhost:8000/docs`.
