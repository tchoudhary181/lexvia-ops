from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import get_db
from app.models.task import Task, TaskSource, TaskStatus
from app.schemas.task import TaskCreate, TaskUpdate, TaskResponse

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("", response_model=List[TaskResponse])
def list_tasks(
    status: Optional[str] = Query(None),
    assigned_to_id: Optional[int] = Query(None),
    client_name: Optional[str] = Query(None),
    month: Optional[str] = Query(None),
    source: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    q = db.query(Task)
    if status and status not in ("", "undefined"):
        q = q.filter(Task.status == status)
    if assigned_to_id is not None:
        q = q.filter(Task.assigned_to_id == assigned_to_id)
    if client_name:
        q = q.filter(Task.client_name.ilike(f"%{client_name}%"))
    if month:
        q = q.filter(
            (Task.created_at >= f"{month}-01") | (Task.delivery_date >= f"{month}-01")
        )
    if source and source not in ("", "undefined"):
        try:
            q = q.filter(Task.source == _task_source(source))
        except (ValueError, KeyError):
            pass
    return q.order_by(Task.created_at.desc()).all()


def _task_source(s: str):
    if not s:
        return TaskSource.MANUAL
    raw = (s or "").strip().lower()
    m = {"cloudlex": TaskSource.CLOUDLEX, "cron": TaskSource.CRON, "csv": TaskSource.CSV, "email": TaskSource.EMAIL, "manual": TaskSource.MANUAL, "support": TaskSource.SUPPORT}
    return m.get(raw, TaskSource.MANUAL)


@router.post("", response_model=TaskResponse)
def create_task(payload: TaskCreate, db: Session = Depends(get_db)):
    task = Task(
        client_name=payload.client_name,
        task_type=payload.task_type,
        task_name=payload.task_name,
        source=_task_source(payload.source),
        matter_name=payload.matter_name,
        date_received=payload.date_received,
        due_date=payload.due_date,
        task_assigned_by=payload.task_assigned_by,
        lead_attorney=payload.lead_attorney,
        attorney=payload.attorney,
        paralegal=payload.paralegal,
        clarification_dates=payload.clarification_dates,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.post("/bulk", response_model=dict)
def bulk_create_tasks(
    payload: List[TaskCreate],
    source: str = "Cloudlex",
    db: Session = Depends(get_db),
):
    created = 0
    for p in payload:
        task = Task(
            client_name=p.client_name,
            task_type=p.task_type,
            task_name=p.task_name,
            source=TaskSource.CLOUDLEX if (source or "").lower() in ("cloudlex", "cron") else _task_source(source or "Manual"),
            matter_name=p.matter_name,
            date_received=p.date_received,
            due_date=p.due_date,
            task_assigned_by=p.task_assigned_by,
            lead_attorney=p.lead_attorney,
            attorney=p.attorney,
            paralegal=p.paralegal,
            clarification_dates=p.clarification_dates,
        )
        db.add(task)
        created += 1
    db.commit()
    return {"created": created}


@router.get("/unassigned", response_model=List[TaskResponse])
def list_unassigned(db: Session = Depends(get_db)):
    return db.query(Task).filter(Task.assigned_to_id.is_(None)).order_by(Task.created_at.desc()).all()


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(task_id: int, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Task not found")
    return task


def _parse_status(s: str) -> TaskStatus:
    raw = (s or "").strip().lower().replace(" ", "_").replace("-", "_")
    if raw == "pending": return TaskStatus.PENDING
    if raw == "assigned": return TaskStatus.ASSIGNED
    if raw in ("in_progress", "wip"): return TaskStatus.WIP
    if raw == "delivered": return TaskStatus.DELIVERED
    if raw in ("non_workable",): return TaskStatus.NON_WORKABLE
    if raw == "reassigned": return TaskStatus.REASSIGNED
    if raw == "not_delivered": return TaskStatus.NOT_DELIVERED
    return TaskStatus.PENDING


@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(task_id: int, payload: TaskUpdate, db: Session = Depends(get_db)):
    from fastapi import HTTPException
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if payload.assigned_to_id is not None:
        task.assigned_to_id = payload.assigned_to_id
    if payload.status is not None:
        task.status = _parse_status(payload.status)
    if payload.source is not None:
        task.source = _task_source(payload.source)
        if task.status == TaskStatus.DELIVERED and task.delivery_date is None:
            task.delivery_date = datetime.utcnow()
    if payload.delivery_date is not None:
        task.delivery_date = payload.delivery_date
    if payload.due_date is not None:
        task.due_date = payload.due_date
    if payload.comments is not None:
        task.comments = payload.comments
    if payload.reason_if_pending is not None:
        task.reason_if_pending = payload.reason_if_pending
    if payload.task_assigned_by is not None:
        task.task_assigned_by = payload.task_assigned_by
    if payload.lead_attorney is not None:
        task.lead_attorney = payload.lead_attorney
    if payload.attorney is not None:
        task.attorney = payload.attorney
    if payload.paralegal is not None:
        task.paralegal = payload.paralegal
    if payload.clarification_dates is not None:
        task.clarification_dates = payload.clarification_dates
    db.commit()
    db.refresh(task)
    return task


@router.get("/pipeline/workload")
def pipeline_workload(db: Session = Depends(get_db)):
    """Analyst workload: task counts per analyst (TL dashboard)."""
    rows = (
        db.query(Task.assigned_to_id, func.count(Task.id).label("count"))
        .filter(Task.assigned_to_id.isnot(None))
        .filter(Task.status.in_([TaskStatus.PENDING, TaskStatus.WIP]))
        .group_by(Task.assigned_to_id)
        .all()
    )
    return [{"analyst_id": r.assigned_to_id, "task_count": r.count} for r in rows]
