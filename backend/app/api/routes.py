"""
Pipeline API endpoints.

Intake → normalize → assign → execute → log → aggregate → report
"""
import logging
from datetime import date, datetime
from typing import Optional, List

from fastapi import APIRouter, Depends, Query, UploadFile, File, HTTPException
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import TaskSource, TaskStatus
from app.intake.service import IntakeService
from app.pipeline.service import PipelineService
from app.execution.service import ExecutionService
from app.day_end.service import DayEndService
from app.reporting.service import ReportingService
from app.hr.service import HRDashboardService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


# ---------- Schemas ----------


class AssignTaskBody(BaseModel):
    task_id: int
    analyst_id: int


class UpdateStatusBody(BaseModel):
    task_id: int
    status: str  # Pending, Assigned, In Progress, Delivered, Non-Workable, Reassigned
    due_date: Optional[datetime] = None
    comments: Optional[str] = None
    changed_by_id: Optional[int] = None


class LogExecutionBody(BaseModel):
    task_id: int
    analyst_id: int
    completed_at: Optional[datetime] = None
    billable_flag: bool = True
    mark_delivered: bool = True


class DayEndEntryBody(BaseModel):
    analyst_id: int
    log_date: str  # YYYY-MM-DD
    category: str  # billable, non_billable, training, etc.
    minutes: int = 0
    description: Optional[str] = None
    task_count: Optional[int] = None


# ---------- Endpoints ----------


@router.post("/upload-intake")
async def upload_intake(
    files: List[UploadFile] = File(..., description="Excel/CSV cron or client reports"),
    source: str = Query("Cron", description="Source tag: Cron, CSV, Email"),
    deduplicate: bool = Query(True),
    db: Session = Depends(get_db),
):
    """
    Module 1 — Task Intake. Ingest files, schema detection, normalize, deduplicate, insert tasks.
    """
    if not files:
        raise HTTPException(status_code=400, detail="At least one file is required.")
    uploaded = []
    for f in files:
        if not f.filename:
            continue
        content = await f.read()
        if (f.filename or "").lower().endswith((".xlsx", ".xls")):
            uploaded.append((f.filename, content))
    if not uploaded:
        raise HTTPException(status_code=400, detail="No valid .xlsx or .xls files provided.")
    try:
        source_enum = TaskSource.CRON if source.lower() in ("cron", "cloudlex") else TaskSource.CSV
    except Exception:
        source_enum = TaskSource.CRON
    service = IntakeService(db)
    result = service.ingest_uploaded_files(uploaded, source=source_enum, deduplicate=deduplicate)
    return result


@router.post("/assign-task")
def assign_task(
    body: AssignTaskBody,
    db: Session = Depends(get_db),
):
    """
    Module 2 — Pipeline. Assign task to analyst; status set to In Progress; Assignment record created.
    """
    service = PipelineService(db)
    task = service.assign_task(body.task_id, body.analyst_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"ok": True, "task_id": task.id, "assigned_to_id": task.assigned_to_id, "status": task.status.value}


def _parse_status(s: str) -> TaskStatus:
    raw = (s or "").strip().lower().replace(" ", "_").replace("-", "_")
    if raw == "pending": return TaskStatus.PENDING
    if raw == "assigned": return TaskStatus.ASSIGNED
    if raw in ("in_progress", "wip", "work_in_progress"): return TaskStatus.WIP
    if raw == "delivered": return TaskStatus.DELIVERED
    if raw in ("non_workable", "non_workable"): return TaskStatus.NON_WORKABLE
    if raw == "reassigned": return TaskStatus.REASSIGNED
    if raw == "not_delivered": return TaskStatus.NOT_DELIVERED
    raise ValueError(f"Invalid status. Use: Pending, Assigned, In Progress, Delivered, Non-Workable, Reassigned")


@router.post("/update-status")
def update_status(
    body: UpdateStatusBody,
    db: Session = Depends(get_db),
):
    """Module 2 — Update task status; optional due_date, comments; audit in status_logs."""
    try:
        status = _parse_status(body.status)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    service = PipelineService(db)
    task = service.update_status(
        body.task_id,
        status,
        due_date=body.due_date,
        comments=body.comments,
        changed_by_id=body.changed_by_id,
    )
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"ok": True, "task_id": task.id, "status": task.status.value}


@router.post("/log-execution")
def log_execution(
    body: LogExecutionBody,
    db: Session = Depends(get_db),
):
    """
    Module 3 — Agent Execution Tracker. Log task completion (task_id, analyst, completion_time).
    Optionally set task to Delivered.
    """
    service = ExecutionService(db)
    log = service.log_completion(
        body.task_id,
        body.analyst_id,
        completed_at=body.completed_at,
        billable_flag=body.billable_flag,
        mark_delivered=body.mark_delivered,
    )
    if not log:
        raise HTTPException(status_code=404, detail="Task not found")
    return {
        "ok": True,
        "execution_log_id": log.id,
        "task_id": log.task_id,
        "analyst_id": log.analyst_id,
        "completed_at": log.completed_at.isoformat(),
        "billable_flag": log.billable_flag,
    }


@router.post("/day-end-entry")
def day_end_entry(
    body: DayEndEntryBody,
    db: Session = Depends(get_db),
):
    """
    Module 4 — Day-End Productivity Logger. Create daily analyst log (billable / non-billable, minutes).
    """
    try:
        log_date = datetime.strptime(body.log_date[:10], "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="log_date must be YYYY-MM-DD")
    service = DayEndService(db)
    entry = service.create_entry(
        analyst_id=body.analyst_id,
        log_date=log_date,
        category=body.category,
        minutes=body.minutes,
        description=body.description,
        task_count=body.task_count,
    )
    return {"ok": True, "id": entry.id, "analyst_id": entry.analyst_id, "log_date": entry.log_date.isoformat(), "category": entry.category}


@router.get("/generate-status-report")
def generate_status_report(
    report_date: str = Query(..., description="Report date YYYY-MM-DD", alias="date"),
    client_name: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Module 5 — Status Reporting. Get client daily status data (by client, status, count)."""
    service = ReportingService(db)
    return service.get_daily_status_data(report_date, client_name)


@router.get("/generate-status-report/csv", response_class=PlainTextResponse)
def generate_status_report_csv(
    report_date: str = Query(..., description="Report date YYYY-MM-DD", alias="date"),
    client_name: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Module 5 — Export ClientStatusReport.csv."""
    service = ReportingService(db)
    csv_content = service.generate_status_report_csv(report_date, client_name)
    return PlainTextResponse(
        csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=ClientStatusReport.csv"},
    )


@router.get("/generate-monthly-report")
def generate_monthly_report(
    month: str = Query(..., description="Month YYYY-MM"),
    client_name: Optional[str] = Query(None),
    use_production_entries: bool = Query(True, description="Use production_entries table; else delivered tasks"),
    db: Session = Depends(get_db),
):
    """Module 6 — Monthly Production Aggregator. Client totals, task totals, analyst totals."""
    service = ReportingService(db)
    return service.get_monthly_production_data(month, client_name, use_production_entries)


@router.get("/generate-monthly-report/csv", response_class=PlainTextResponse)
def generate_monthly_report_csv(
    month: str = Query(..., description="Month YYYY-MM"),
    client_name: Optional[str] = Query(None),
    use_production_entries: bool = Query(True),
    db: Session = Depends(get_db),
):
    """Module 6 — Export monthly production CSV."""
    service = ReportingService(db)
    csv_content = service.generate_monthly_report_csv(month, client_name, use_production_entries)
    return PlainTextResponse(
        csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=MonthlyProduction_{month}.csv"},
    )


@router.get("/generate-hr-dashboard")
def generate_hr_dashboard_data(
    month: str = Query(..., description="Month YYYY-MM"),
    minutes_per_day: int = Query(480),
    working_days: int = Query(22),
    db: Session = Depends(get_db),
):
    """Module 7 — HR Productivity. Productivity list (volume, minutes, utilization %)."""
    service = HRDashboardService(db)
    return service.get_productivity(month, minutes_per_day, working_days)


@router.get("/leaderboard")
def analyst_leaderboard(
    month: str = Query(..., description="Month YYYY-MM"),
    minutes_per_day: int = Query(480),
    working_days: int = Query(22),
    db: Session = Depends(get_db),
):
    """Bonus — Analyst performance leaderboard by utilization % (desc)."""
    service = HRDashboardService(db)
    rows = service.get_productivity(month, minutes_per_day, working_days)
    sorted_rows = sorted(rows, key=lambda x: (x["utilization_pct"], x["total_volume"]), reverse=True)
    return [{"rank": i + 1, **r} for i, r in enumerate(sorted_rows)]


@router.get("/day-end-entries")
def list_day_end_entries(
    analyst_id: Optional[int] = Query(None),
    log_date: Optional[str] = Query(None, description="YYYY-MM-DD"),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Module 4 — List day-end log entries with optional filters."""
    service = DayEndService(db)
    from_d = datetime.strptime(from_date[:10], "%Y-%m-%d").date() if from_date else None
    to_d = datetime.strptime(to_date[:10], "%Y-%m-%d").date() if to_date else None
    log_d = datetime.strptime(log_date[:10], "%Y-%m-%d").date() if log_date else None
    entries = service.list_by_analyst_date(analyst_id=analyst_id, log_date=log_d, from_date=from_d, to_date=to_d)
    return [
        {
            "id": e.id,
            "analyst_id": e.analyst_id,
            "log_date": e.log_date.isoformat(),
            "category": e.category,
            "minutes": e.minutes,
            "description": e.description,
            "task_count": e.task_count,
        }
        for e in entries
    ]


@router.get("/generate-hr-dashboard/csv", response_class=PlainTextResponse)
def generate_hr_dashboard_csv(
    month: str = Query(..., description="Month YYYY-MM"),
    minutes_per_day: int = Query(480),
    working_days: int = Query(22),
    db: Session = Depends(get_db),
):
    """Module 7 — Export HRDashboard.csv."""
    service = HRDashboardService(db)
    csv_content = service.generate_hr_dashboard_csv(month, minutes_per_day, working_days)
    return PlainTextResponse(
        csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=HRDashboard_{month}.csv"},
    )
