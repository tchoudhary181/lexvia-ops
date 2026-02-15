"""
Billing module: aggregate billable execution logs by client; apply client_rates; total billable value.
Single source: execution_logs (billable_flag=True) + tasks (client) + client_rates.
"""
import logging
from datetime import datetime
from typing import List, Optional

from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models import ExecutionLog, Task, ClientRate, Client

logger = logging.getLogger(__name__)


def _month_range(month: str):
    start = datetime.strptime(f"{month}-01", "%Y-%m-%d").date()
    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1, day=1)
    else:
        end = start.replace(month=start.month + 1, day=1)
    return start, end


class BillingService:
    """Compute billing summary from execution_logs and client_rates."""

    def __init__(self, db: Session):
        self.db = db

    def get_billing_summary(
        self,
        month: Optional[str] = None,
        client_id: Optional[int] = None,
    ) -> List[dict]:
        """
        Aggregate per client: task count (billable), rate per task, total billable value.
        If month is set, filter execution logs to that month. If client_id set, filter to that client.
        """
        # Build query: execution_logs join tasks, filter billable_flag=True
        q = (
            self.db.query(
                Task.client_name,
                Task.client_id,
                Task.task_type,
                func.count(ExecutionLog.id).label("task_count"),
            )
            .join(ExecutionLog, ExecutionLog.task_id == Task.id)
            .filter(ExecutionLog.billable_flag.is_(True))
            .group_by(Task.client_id, Task.client_name, Task.task_type)
        )
        if month:
            start, end = _month_range(month)
            q = q.filter(
                ExecutionLog.completed_at >= datetime.combine(start, datetime.min.time()),
                ExecutionLog.completed_at < datetime.combine(end, datetime.min.time()),
            )
        if client_id is not None:
            q = q.filter(Task.client_id == client_id)
        rows = q.all()

        # Rates: client_id -> task_type -> rate; client_id -> None -> default rate
        rates_rows = self.db.query(ClientRate).all()
        rates = {}
        for r in rates_rows:
            rates.setdefault(r.client_id, {})[r.task_type] = r.rate_per_task
        client_default = {r.client_id: r.rate_per_task for r in rates_rows if r.task_type is None}

        # Resolve client_id from client_name when task has no client_id (e.g. intake-only)
        client_by_name = {c.name.strip().lower(): c.id for c in self.db.query(Client).all() if c.name}
        # Build summary: client_name, task_count, rate_per_task, total_value, currency
        result = []
        for r in rows:
            client_id = r.client_id
            if not client_id and r.client_name:
                client_id = client_by_name.get((r.client_name or "").strip().lower())
            rate = None
            if client_id and client_id in rates:
                rate = rates[client_id].get(r.task_type) or rates[client_id].get(None)
            if rate is None and client_id and client_id in client_default:
                rate = client_default[client_id]
            if rate is None:
                rate = 0.0
            total_value = (r.task_count or 0) * rate
            result.append({
                "client_id": client_id,
                "client_name": r.client_name,
                "task_type": r.task_type,
                "task_count": r.task_count,
                "rate_per_task": rate,
                "total_value": round(total_value, 2),
                "currency": "USD",
            })
        return result
