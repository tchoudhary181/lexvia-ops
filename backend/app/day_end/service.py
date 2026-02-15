"""
Module 4 — Day-End Productivity Logger service.
Daily analyst logs with category (billable / non_billable / training etc.) and minutes.
"""
import logging
from datetime import date
from typing import List, Optional

from sqlalchemy.orm import Session

from app.models import DayEndLog

logger = logging.getLogger(__name__)


class DayEndService:
    """Create and list day-end log entries."""

    def __init__(self, db: Session):
        self.db = db

    def create_entry(
        self,
        analyst_id: int,
        log_date: date,
        category: str,
        minutes: int = 0,
        description: Optional[str] = None,
        task_count: Optional[int] = None,
    ) -> DayEndLog:
        """Create a day-end log entry."""
        entry = DayEndLog(
            analyst_id=analyst_id,
            log_date=log_date,
            category=(category or "billable").strip(),
            description=description,
            minutes=max(0, minutes),
            task_count=task_count,
        )
        self.db.add(entry)
        self.db.commit()
        self.db.refresh(entry)
        return entry

    def list_by_analyst_date(
        self,
        analyst_id: Optional[int] = None,
        log_date: Optional[date] = None,
        from_date: Optional[date] = None,
        to_date: Optional[date] = None,
    ) -> List[DayEndLog]:
        """List day-end logs with optional filters."""
        q = self.db.query(DayEndLog)
        if analyst_id is not None:
            q = q.filter(DayEndLog.analyst_id == analyst_id)
        if log_date is not None:
            q = q.filter(DayEndLog.log_date == log_date)
        if from_date is not None:
            q = q.filter(DayEndLog.log_date >= from_date)
        if to_date is not None:
            q = q.filter(DayEndLog.log_date <= to_date)
        return q.order_by(DayEndLog.log_date.desc(), DayEndLog.id.desc()).all()
