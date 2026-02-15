"""
Module 2 — Pipeline / Assignment. Team leads assign tasks, change status, set due date, comments.
Lifecycle: Pending → Assigned → In Progress → Delivered | Non-Workable | Reassigned. Audit via status_logs.
"""
import logging
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models import Task, TaskStatus, Assignment, StatusLog

logger = logging.getLogger(__name__)


def _log_status_change(
    db: Session,
    task_id: int,
    from_status: str,
    to_status: str,
    changed_by_id: Optional[int] = None,
    comment: Optional[str] = None,
) -> None:
    db.add(StatusLog(
        task_id=task_id,
        from_status=from_status,
        to_status=to_status,
        changed_by_id=changed_by_id,
        comment=comment,
    ))


class PipelineService:
    """Assign tasks, update status, due date, comments. Maintains assignment and status audit log."""

    def __init__(self, db: Session):
        self.db = db

    def assign_task(
        self,
        task_id: int,
        analyst_id: int,
        changed_by_id: Optional[int] = None,
    ) -> Optional[Task]:
        """Assign task to analyst; status → Assigned; create Assignment and StatusLog."""
        task = self.db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return None
        from_status = task.status.value if task.status else "Pending"
        task.assigned_to_id = analyst_id
        task.status = TaskStatus.ASSIGNED
        self.db.add(Assignment(task_id=task_id, analyst_id=analyst_id))
        _log_status_change(self.db, task_id, from_status, TaskStatus.ASSIGNED.value, changed_by_id=changed_by_id)
        self.db.commit()
        self.db.refresh(task)
        return task

    def update_status(
        self,
        task_id: int,
        status: TaskStatus,
        delivery_date: Optional[datetime] = None,
        due_date: Optional[datetime] = None,
        comments: Optional[str] = None,
        changed_by_id: Optional[int] = None,
    ) -> Optional[Task]:
        """Update task status; optional due_date, comments; write StatusLog."""
        task = self.db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return None
        from_status = task.status.value if task.status else "Pending"
        to_status = status.value
        task.status = status
        if status == TaskStatus.DELIVERED and task.delivery_date is None:
            task.delivery_date = delivery_date or datetime.utcnow()
        if due_date is not None:
            task.due_date = due_date
        if comments is not None:
            task.comments = comments
        _log_status_change(self.db, task_id, from_status, to_status, changed_by_id=changed_by_id, comment=comments)
        self.db.commit()
        self.db.refresh(task)
        return task
