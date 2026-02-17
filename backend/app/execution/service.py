"""
Module 3 — Agent Execution Tracker.
When analyst marks Delivered: create ExecutionLog { task_id, analyst_id, completed_at, billable_flag }.
"""
import logging
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from app.models import ExecutionLog, Task, TaskStatus, Analyst

logger = logging.getLogger(__name__)


class ExecutionService:
    """Log task completion (mark delivered) with completed_at and billable_flag."""

    def __init__(self, db: Session):
        self.db = db

    def log_completion(
        self,
        task_id: int,
        analyst_id: int,
        completed_at: Optional[datetime] = None,
        billable_flag: bool = True,
        mark_delivered: bool = True,
    ) -> Optional[ExecutionLog]:
        """
        Create ExecutionLog (task_id, analyst_id, completed_at, billable_flag).
        If mark_delivered, set task status to Delivered and delivery_date.
        """
        task = self.db.query(Task).filter(Task.id == task_id).first()
        if not task:
            return None
        analyst = self.db.query(Analyst).filter(Analyst.id == analyst_id).first()
        analyst_name = (analyst.full_name or analyst.initials or "") if analyst else ""
        completed = completed_at or datetime.utcnow()
        log = ExecutionLog(
            task_id=task_id,
            analyst_id=analyst_id,
            analyst_name=analyst_name,
            completed_at=completed,
            billable_flag=billable_flag,
        )
        self.db.add(log)
        if mark_delivered:
            task.status = TaskStatus.DELIVERED
            task.delivery_date = completed
        self.db.commit()
        self.db.refresh(log)
        return log
