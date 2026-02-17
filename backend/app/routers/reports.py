from datetime import datetime, date as date_type
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models.task import Task, TaskStatus
import io
import openpyxl

router = APIRouter(prefix="/reports", tags=["reports"])


def _month_range(month: str):
    """Return (start, end) datetime for month YYYY-MM."""
    start = datetime.strptime(f"{month}-01", "%Y-%m-%d")
    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1, day=1)
    else:
        end = start.replace(month=start.month + 1, day=1)
    return start, end


@router.get("/daily-status")
def daily_status_report(
    date: str = Query(...),
    client_name: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Daily: client → task count → delivery status."""
    q = (
        db.query(Task.client_name, Task.status, func.count(Task.id).label("count"))
        .filter(func.date(Task.delivery_date) == date)
        .group_by(Task.client_name, Task.status)
    )
    if client_name:
        q = q.filter(Task.client_name.ilike(f"%{client_name}%"))
    rows = q.all()
    return [
        {"client_name": r.client_name, "status": r.status, "count": r.count}
        for r in rows
    ]


@router.get("/monthly-production")
def monthly_production_report(
    month: str = Query(...),
    client_name: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    """Monthly: client → analyst → task totals (from delivered tasks)."""
    start, end = _month_range(month)
    q = (
        db.query(
            Task.client_name,
            Task.assigned_to_id,
            Task.task_type,
            func.count(Task.id).label("count"),
        )
        .filter(Task.status == TaskStatus.DELIVERED)
        .filter(Task.delivery_date >= start, Task.delivery_date < end)
        .group_by(Task.client_name, Task.assigned_to_id, Task.task_type)
    )
    if client_name:
        q = q.filter(Task.client_name.ilike(f"%{client_name}%"))
    rows = q.all()
    return [
        {
            "client_name": r.client_name,
            "analyst_id": r.assigned_to_id,
            "task_type": r.task_type,
            "count": r.count,
        }
        for r in rows
    ]


@router.get("/hr-productivity")
def hr_productivity_from_tasks(
    month: str = Query(...),
    minutes_per_day: int = Query(480),
    working_days: int = Query(22),
    db: Session = Depends(get_db),
):
    """HR productivity from delivered tasks: by analyst, task count × APT = minutes. Utilization %."""
    from app.models.apt import APTConfig
    start, end = _month_range(month)
    rows = (
        db.query(Task.assigned_to_id, Task.task_type, func.count(Task.id).label("count"))
        .filter(Task.status == TaskStatus.DELIVERED)
        .filter(Task.assigned_to_id.isnot(None))
        .filter(Task.delivery_date >= start, Task.delivery_date < end)
        .group_by(Task.assigned_to_id, Task.task_type)
        .all()
    )
    apt_map = {a.task_type: a.minutes for a in db.query(APTConfig).all()}
    by_analyst = {}
    for r in rows:
        mins = apt_map.get(r.task_type, 0) * r.count
        by_analyst.setdefault(r.assigned_to_id, {"volume": 0, "minutes": 0})
        by_analyst[r.assigned_to_id]["volume"] += r.count
        by_analyst[r.assigned_to_id]["minutes"] += mins
    available = minutes_per_day * working_days
    return [
        {
            "analyst_id": aid,
            "total_volume": d["volume"],
            "total_minutes": d["minutes"],
            "minutes_available": available,
            "utilization_pct": round(min((d["minutes"] / available * 100) if available else 0, 120), 1),
        }
        for aid, d in by_analyst.items()
    ]


@router.get("/monthly-production/export")
def monthly_production_export(
    month: str = Query(...),
    db: Session = Depends(get_db),
):
    """Export monthly production to Excel."""
    from app.models.analyst import Analyst
    start, end = _month_range(month)
    q = (
        db.query(
            Task.client_name,
            Task.assigned_to_id,
            Task.task_type,
            func.count(Task.id).label("count"),
        )
        .filter(Task.status == TaskStatus.DELIVERED)
        .filter(Task.delivery_date >= start, Task.delivery_date < end)
        .group_by(Task.client_name, Task.assigned_to_id, Task.task_type)
    )
    rows = q.all()
    analysts = {a.id: a.initials for a in db.query(Analyst).all()}
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = f"Production_{month}"
    ws.append(["Client", "Analyst", "Task Type", "Count"])
    for r in rows:
        ws.append([r.client_name, analysts.get(r.assigned_to_id, ""), r.task_type, r.count])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=Lexvia_Production_{month}.xlsx"},
    )
