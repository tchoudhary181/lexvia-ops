# Lexvia Ops Management System

**Jira + Workforce Analytics + Billing Tracker — customized for Lexvia.**

- **Module 1 — Task Intake Engine**: Cron/email parser → Central Task DB; manual add.
- **Module 2 — Pipeline / Allocation Dashboard**: TL sees unassigned/assigned, status, deadlines, analyst workload; assign via dropdown.
- **Module 3 — Agent Work Console**: My tasks; status buttons (Delivered, WIP, Non-workable); instant sync.
- **Module 4 — Auto Reporting Engine**: Daily Status Report, Monthly Production Report; export Excel.
- **Module 5 — HR Productivity Engine**: Task count × APT = productivity; analyst utilization %; zero manual counting.

## Architecture

```
Email/Cron → Central Task DB → Allocation Dashboard → Agent Updates → Auto Reports + HR Analytics
```

- **Backend**: FastAPI, PostgreSQL, SQLAlchemy
- **Frontend**: React (Vite)
- **Optional**: Celery/Cron for email parsing; Docker Compose for full stack

## Quick start (local, no Docker)

### 1. PostgreSQL

Create a database and user:

```bash
createdb lexvia_ops
# or in psql: CREATE USER lexvia WITH PASSWORD 'lexvia'; CREATE DATABASE lexvia_ops OWNER lexvia;
```

### 2. Backend

```bash
cd lexvia-ops/backend
python -m venv venv
# Windows: venv\Scripts\activate
# Mac/Linux: source venv/bin/activate
pip install -r requirements.txt
```

Set env (or create `.env`):

```bash
# Windows PowerShell
$env:DATABASE_URL="postgresql://lexvia:lexvia@localhost:5432/lexvia_ops"
# Or .env file: DATABASE_URL=postgresql://lexvia:lexvia@localhost:5432/lexvia_ops
```

Run:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API docs: http://localhost:8000/docs

### 3. Frontend

```bash
cd lexvia-ops/frontend
npm install
npm run dev
```

App: http://localhost:3000 (proxies `/api` to backend).

### 4. Seed analysts (optional)

From API docs (http://localhost:8000/docs), POST `/api/v1/analysts` with body `{"name": "Mansi Sen", "initials": "MAS"}` (and others). Or add via a small script.

## Run with Docker

```bash
cd lexvia-ops
docker-compose up -d
```

- Frontend: http://localhost:3000
- Backend: http://localhost:8000
- PostgreSQL: localhost:5432 (user `lexvia`, password `lexvia`, db `lexvia_ops`)

## API overview

| Area | Endpoints |
|------|-----------|
| Tasks | `GET/POST /api/v1/tasks`, `POST /api/v1/tasks/bulk`, `GET /api/v1/tasks/unassigned`, `PATCH /api/v1/tasks/{id}`, `GET /api/v1/tasks/pipeline/workload` |
| Analysts | `GET/POST /api/v1/analysts` |
| Clients | `GET/POST /api/v1/clients` |
| APT | `GET/POST /api/v1/apt` |
| Production | `GET/POST /api/v1/production`, `GET /api/v1/production/hr-productivity` |
| Reports | `GET /api/v1/reports/daily-status`, `GET /api/v1/reports/monthly-production`, `GET /api/v1/reports/monthly-production/export` |

## Task intake: CSV/XLSX upload and Cron/email

- **Upload CSV or XLSX**: On the Task Intake page, use **Upload CSV or XLSX**. First row can be headers (e.g. Client's Name, Task Type, Task Name, Due Date). Cloudlex-style column names are supported.
- **Cron/email parser**: Set `IMAP_HOST`, `IMAP_USER`, `IMAP_PASSWORD` (and optionally `IMAP_FOLDER`, `IMAP_USE_SSL`) in backend `.env`. Then trigger intake with:
  ```bash
  curl -X POST "http://localhost:8000/api/v1/intake/run-email?max_emails=50"
  ```
  Schedule this with cron (e.g. every hour) or a scheduler. The service parses CSV attachments and plain-text/CSV-style email bodies into tasks and inserts them into the central task DB (source: Email).

## Flush the database

To **empty all tables** (delete all data but keep table structure), stop the backend, then from the **backend** folder run:

```bash
python -m app.scripts.flush_db
```

Uses PostgreSQL `TRUNCATE ... RESTART IDENTITY CASCADE` on: `report_runs`, `production_entries`, `tasks`, `apt_config`, `analysts`, `clients`. After this, the app will start with no tasks, analysts, production data, or APT; you can re-add analysts/APT and re-upload reports.

## Troubleshooting

### Internal server error (500)

1. **Check the backend terminal** (where uvicorn runs) for the Python traceback when the error occurs.
2. **Missing `analysts.name` column**  
   If the traceback says the column `name` does not exist on `analysts`, the DB was created before that column was added. With **PostgreSQL running** and from the **backend** folder run:
   ```bash
   python -m app.scripts.add_analyst_name
   ```
   Ensure no other env var overrides `DATABASE_URL`; your `.env` should have:
   `DATABASE_URL=postgresql://lexvia:lexvia@localhost:5432/lexvia_ops`
3. **MySQL connection refused**  
   If the app or script tries to connect to MySQL, fix `DATABASE_URL` in `.env` to the PostgreSQL URL above and restart the backend.

## Next steps

- **Auth**: Add JWT or session auth; protect routes by role (TL, Agent, HR).
- **PDF export**: Use ReportLab or WeasyPrint for PDF reports.
- **Billing**: Add a billing module that reads from monthly production and APT to generate client invoices.
