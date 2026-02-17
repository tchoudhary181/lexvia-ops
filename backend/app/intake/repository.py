"""
Repository: persist intake tasks and check for duplicates.
"""
import logging
from datetime import date, timedelta
from typing import List, Set, Tuple

from sqlalchemy.orm import Session

from app.models import Task, TaskSource

logger = logging.getLogger(__name__)


class TaskIntakeRepository:
    """Persist normalized task records and support deduplication."""

    def __init__(self, db: Session):
        self.db = db

    def exists_similar(
        self,
        client_name: str,
        matter_name: str,
        task_type: str,
        date_received: date | None,
        within_days: int = 0,
    ) -> bool:
        """
        Return True if a task with same client + matter + task_type + date already exists.
        within_days=0: exact date match. within_days>0: match if date_received in [d - within_days, d + within_days].
        """
        q = self.db.query(Task).filter(
            Task.client_name == client_name,
            Task.task_type == task_type,
        )
        if matter_name:
            q = q.filter(Task.matter_name == matter_name)
        else:
            q = q.filter((Task.matter_name == "") | (Task.matter_name.is_(None)))
        if date_received is not None:
            if within_days and within_days > 0:
                lo = date_received - timedelta(days=within_days)
                hi = date_received + timedelta(days=within_days)
                q = q.filter(Task.date_received >= lo, Task.date_received <= hi)
            else:
                q = q.filter(Task.date_received == date_received)
        else:
            q = q.filter(Task.date_received.is_(None))
        return q.first() is not None

    def insert_tasks(
        self,
        tasks: List[dict],
        source: TaskSource = TaskSource.CRON,
        deduplicate: bool = True,
        within_days: int = 0,
    ) -> Tuple[int, int]:
        """
        Insert task records. Each dict: client_name, matter_name (optional), task_type, task_name, date_received.
        Deduplicate by client + matter + task_type + date. Returns (inserted_count, skipped_duplicate_count).
        """
        inserted = 0
        skipped = 0
        seen: Set[tuple] = set()

        for t in tasks:
            client_name = (t.get("client_name") or "").strip() or "Unknown"
            matter_name = (t.get("matter_name") or "").strip() or ""
            task_type = (t.get("task_type") or "").strip() or "Other"
            task_name = (t.get("task_name") or task_type).strip()
            date_received = t.get("date_received")

            key = (client_name, matter_name, task_type, (date_received.isoformat() if date_received else ""))
            if key in seen:
                skipped += 1
                continue
            seen.add(key)

            if deduplicate and self.exists_similar(client_name, matter_name, task_type, date_received, within_days):
                skipped += 1
                continue

            task = Task(
                client_name=client_name,
                matter_name=matter_name or None,
                task_type=task_type,
                task_name=task_name,
                source=source,
                date_received=date_received,
            )
            self.db.add(task)
            inserted += 1

        if inserted:
            self.db.commit()
        return inserted, skipped
