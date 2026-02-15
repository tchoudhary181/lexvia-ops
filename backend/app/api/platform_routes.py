"""
Platform API: spec-aligned endpoints. Single source of truth; no spreadsheet chaining.

POST /upload-intake
POST /assign-task
PATCH /update-status
POST /mark-delivered
GET /daily-status-report
GET /monthly-production
GET /hr-dashboard
GET /billing-summary
"""
import logging
from datetime import datetime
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
from app.reporting.service import ReportingService
from app.hr.service import HRDashboardService
from app.billing.service import BillingService

logger = logging.getLogger(__name__)

platform_router = APIRouter(tags=["platform"])


class AssignTaskBody(BaseModel):
    task_id: int
    analyst_id: int
    changed_by_id: Optional[int] = None


class UpdateStatusBody(BaseModel):
    task_id: int
    status: str
    due_date: Optional[datetime] = None
    comments: Optional[str] = None
    changed_by_id: Optional[int] = None


class MarkDeliveredBody(BaseModel):
    task_id: int
    analyst_id: int
    completed_at: Optional[datetime] = None
    billable_flag: bool = True


def _parse_status(s: str) -> TaskStatus:
    raw = (s or "").strip().lower().replace(" ", "_").replace("-", "_")
    if raw == "pending": return TaskStatus.PENDING
    if raw == "assigned": return TaskStatus.ASSIGNED
    if raw in ("in_progress", "wip", "work_in_progress"): return TaskStatus.WIP
    if raw == "delivered": return TaskStatus.DELIVERED
    if raw in ("non_workable",): return TaskStatus.NON_WORKABLE
    if raw == "reassigned": return TaskStatus.REASSIGNED
    if raw == "not_delivered": return TaskStatus.NOT_DELIVERED
    raise ValueError(f"Invalid status: {s}")


@platform_router.post("/upload-intake")
async def upload_intake(
    files: List[UploadFile] = File(..., description="Excel/CSV cron or client reports"),
    source: str = Query("Cron"),
    deduplicate: bool = Query(True),
    db: Session = Depends(get_db),
):
    """Task Intake: ingest files, normalize, deduplicate by client+matter+task_type+date."""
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
    source_enum = TaskSource.CRON if (source or "").lower() in ("cron", "cloudlex") else TaskSource.CSV
    service = IntakeService(db)
    return service.ingest_uploaded_files(uploaded, source=source_enum, deduplicate=deduplicate)


@platform_router.post("/assign-task")
def assign_task(body: AssignTaskBody, db: Session = Depends(get_db)):
    """Pipeline: assign task to analyst; status → Assigned; audit log."""
    service = PipelineService(db)
    task = service.assign_task(body.task_id, body.analyst_id, changed_by_id=body.changed_by_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"ok": True, "task_id": task.id, "assigned_to_id": task.assigned_to_id, "status": task.status.value}


@platform_router.patch("/update-status")
def update_status(body: UpdateStatusBody, db: Session = Depends(get_db)):
    """Pipeline: change task status; optional due_date, comments; status_logs audit."""
    try:
        status = _parse_status(body.status)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    service = PipelineService(db)
    task = service.update_status(
        body.task_id, status,
        due_date=body.due_date, comments=body.comments, changed_by_id=body.changed_by_id,
    )
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    return {"ok": True, "task_id": task.id, "status": task.status.value}


@platform_router.post("/mark-delivered")
def mark_delivered(body: MarkDeliveredBody, db: Session = Depends(get_db)):
    """Execution: when analyst marks Delivered — create ExecutionLog (task_id, analyst_id, completed_at, billable_flag)."""
    service = ExecutionService(db)
    log = service.log_completion(
        body.task_id, body.analyst_id,
        completed_at=body.completed_at, billable_flag=body.billable_flag, mark_delivered=True,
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


@platform_router.get("/daily-status-report")
def daily_status_report(
    date: str = Query(..., description="Report date YYYY-MM-DD"),
    client_name: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Daily Status Engine: tasks delivered today, pending, in progress by client. Auto-generated."""
    service = ReportingService(db)
    return service.get_daily_status_data(date, client_name)


@platform_router.get("/daily-status-report/csv", response_class=PlainTextResponse)
def daily_status_report_csv(
    date: str = Query(..., description="YYYY-MM-DD"),
    client_name: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Export ClientStatusReport.csv."""
    service = ReportingService(db)
    csv_content = service.generate_status_report_csv(date, client_name)
    return PlainTextResponse(
        csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=ClientStatusReport.csv"},
    )


@platform_router.get("/monthly-production")
def monthly_production(
    month: str = Query(..., description="YYYY-MM"),
    client_name: Optional[str] = Query(None),
    source: str = Query("execution", description="execution | production_entries | tasks"),
    db: Session = Depends(get_db),
):
    """Monthly Production Engine: client, task_type, analyst, total_count. From execution_logs by default."""
    service = ReportingService(db)
    use_execution = source == "execution"
    use_production_entries = source == "production_entries"
    return service.get_monthly_production_data(
        month, client_name,
        use_production_entries=use_production_entries,
        use_execution_logs=use_execution,
    )


@platform_router.get("/hr-dashboard")
def hr_dashboard(
    month: str = Query(...),
    minutes_per_day: int = Query(480),
    working_days: int = Query(22),
    db: Session = Depends(get_db),
):
    """HR Productivity: MinutesProduced = count×APT; Utilization = MinutesProduced / AvailableMinutes."""
    service = HRDashboardService(db)
    return service.get_productivity(month, minutes_per_day, working_days)


@platform_router.get("/hr-dashboard/csv", response_class=PlainTextResponse)
def hr_dashboard_csv(
    month: str = Query(...),
    minutes_per_day: int = Query(480),
    working_days: int = Query(22),
    db: Session = Depends(get_db),
):
    """Export HRDashboard.csv."""
    service = HRDashboardService(db)
    csv_content = service.generate_hr_dashboard_csv(month, minutes_per_day, working_days)
    return PlainTextResponse(
        csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=HRDashboard_{month}.csv"},
    )


@platform_router.get("/billing-summary")
def billing_summary(
    month: Optional[str] = Query(None, description="YYYY-MM; omit for all-time"),
    client_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    """Billing: per client task count, rate per task, total billable value. From execution_logs + client_rates."""
    service = BillingService(db)
    return service.get_billing_summary(month=month, client_id=client_id)
