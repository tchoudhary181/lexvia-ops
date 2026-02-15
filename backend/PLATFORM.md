# Lexvia Operations & Productivity Management Platform

Full workflow platform — single source of truth database; no spreadsheet chaining.

## Lifecycle

**Task Intake → Assignment → Execution → Daily Reporting → Monthly Aggregation → HR Productivity → Billing**

---

## 1. Task Intake Module

- **Inputs:** Cron task report (Excel/CSV), manual upload, client email (future-ready).
- **Model:** `Task { id, client_id, matter_name, task_type, received_date (date_received), source, status }` — status default **Pending**.
- **Deduplication:** `client + matter + task_type + date` (idempotent ingestion).

**API:** `POST /api/v1/upload-intake`

---

## 2. Pipeline / Assignment Module

- Team leads: assign tasks, change status, set due date, add comments.
- **Lifecycle:** Pending → **Assigned** → In Progress → **Delivered** | Non-Workable | **Reassigned**.
- **Audit:** `assignments` table + `status_logs` (from_status, to_status, changed_at, changed_by_id).

**API:** `POST /api/v1/assign-task`, `PATCH /api/v1/update-status`

---

## 3. Execution Module

- When analyst marks **Delivered**: create  
  `ExecutionLog { task_id, analyst_id, completed_at, billable_flag }`.

**API:** `POST /api/v1/mark-delivered`

---

## 4. Daily Status Engine

- **Aggregate:** Tasks delivered today, pending, in progress (by client).
- **Export:** ClientStatusReport (auto-generated).

**API:** `GET /api/v1/daily-status-report`, `GET /api/v1/daily-status-report/csv`

---

## 5. Monthly Production Engine

- **Source:** Execution logs (single source) or production_entries / delivered tasks.
- **Aggregate:** Client, Task Type, Analyst, Month → `MonthlyProduction { client, task_type, analyst, total_count }`.

**API:** `GET /api/v1/monthly-production?month=YYYY-MM&source=execution`

---

## 6. HR Productivity Engine

- **Inputs:** Monthly production (or production_entries), APT mapping.
- **APT:** `{ task_type, avg_processing_time_minutes }`.
- **Calculations:**  
  `MinutesProduced = total_count × APT`  
  `AvailableMinutes = working_days × hours × 60`  
  `Utilization = MinutesProduced / AvailableMinutes`
- **Export:** HRDashboard.

**API:** `GET /api/v1/hr-dashboard`, `GET /api/v1/hr-dashboard/csv`

---

## 7. Billing Module (Optional)

- **Aggregate per client:** Task count (billable), rate per task (`client_rates`), total billable value.
- **API:** `GET /api/v1/billing-summary?month=YYYY-MM`

---

## Database Tables

| Table             | Purpose                          |
|------------------|-----------------------------------|
| clients          | Dynamic clients                  |
| analysts         | Dynamic analysts                 |
| tasks            | Normalized tasks (matter_name, status) |
| assignments      | Assignment audit                 |
| execution_logs   | completed_at, billable_flag      |
| status_logs      | Status change audit              |
| apt_config       | APT mapping (task_type, minutes) |
| production_entries | Optional volume import        |
| client_rates     | Billing rates per client/task_type |
| day_end_logs     | Day-end productivity logs        |

---

## API Endpoints (prefix `/api/v1`)

| Method | Endpoint                  | Description                    |
|--------|---------------------------|--------------------------------|
| POST   | /upload-intake            | Task intake (files, dedupe)    |
| POST   | /assign-task              | Assign task → Assigned         |
| PATCH  | /update-status            | Status, due_date, comments     |
| POST   | /mark-delivered           | ExecutionLog + Delivered       |
| GET    | /daily-status-report      | Delivered today, pending, WIP  |
| GET    | /daily-status-report/csv  | ClientStatusReport.csv         |
| GET    | /monthly-production       | Client, task_type, analyst     |
| GET    | /hr-dashboard             | Productivity, utilization     |
| GET    | /hr-dashboard/csv         | HRDashboard.csv                |
| GET    | /billing-summary          | Per-client billable value      |

Legacy routes under `/api/v1/pipeline/` and `/api/v1/tasks`, etc. remain available.

---

## Structure

- **core/** — `app.core` (exceptions, enums)
- **modules/** — `app.modules` + `app.intake`, `app.pipeline`, `app.execution`, `app.reporting`, `app.hr`, `app.billing`
- **database/** — `app.database`
- **api/** — `app.api` (platform_routes, routes)

Dynamic task types, clients, analysts; config-driven APT; multi-firm support; error handling and audit logs throughout.
