"""
Module 5 — Status Reporting: aggregation by client, task summaries, ClientStatusReport.csv.
Module 6 — Monthly Production Aggregator: client totals, task totals, analyst totals.
"""
import csv
import io
import logging
from datetime import datetime, date
from typing import List, Optional

from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models import Task, TaskStatus, Analyst, ProductionEntry, ExecutionLog

logger = logging.getLogger(__name__)


def _month_range(month: str):
    """Return (start, end) date for month YYYY-MM."""
    start = datetime.strptime(f"{month}-01", "%Y-%m-%d").date()
    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1, day=1)
    else:
        end = start.replace(month=start.month + 1, day=1)
    return start, end


class ReportingService:
    """Generate client status reports and monthly production aggregates with CSV exports."""

    def __init__(self, db: Session):
        self.db = db

    # ---------- Module 5: Status Reporting ----------

    def get_daily_status_data(
        self,
        report_date: date | str,
        client_name: Optional[str] = None,
    ) -> List[dict]:
        """
        Daily Status Engine: aggregate by client and status.
        Includes: tasks delivered today (delivery_date = report_date), pending, in progress.
        Auto-generated client-facing daily report.
        """
        if isinstance(report_date, str):
            report_date = datetime.strptime(report_date[:10], "%Y-%m-%d").date()
        # Delivered today
        q_delivered = (
            self.db.query(Task.client_name, func.count(Task.id).label("count"))
            .filter(func.date(Task.delivery_date) == report_date)
            .filter(Task.status == TaskStatus.DELIVERED)
            .group_by(Task.client_name)
        )
        if client_name:
            q_delivered = q_delivered.filter(Task.client_name.ilike(f"%{client_name}%"))
        delivered = {r.client_name: r.count for r in q_delivered.all()}
        # Pending (status Pending or Assigned)
        q_pending = (
            self.db.query(Task.client_name, func.count(Task.id).label("count"))
            .filter(Task.status.in_([TaskStatus.PENDING, TaskStatus.ASSIGNED]))
            .group_by(Task.client_name)
        )
        if client_name:
            q_pending = q_pending.filter(Task.client_name.ilike(f"%{client_name}%"))
        pending = {r.client_name: r.count for r in q_pending.all()}
        # In progress
        q_wip = (
            self.db.query(Task.client_name, func.count(Task.id).label("count"))
            .filter(Task.status == TaskStatus.WIP)
            .group_by(Task.client_name)
        )
        if client_name:
            q_wip = q_wip.filter(Task.client_name.ilike(f"%{client_name}%"))
        in_progress = {r.client_name: r.count for r in q_wip.all()}
        all_clients = set(delivered) | set(pending) | set(in_progress)
        return [
            {
                "client_name": c,
                "delivered_today": delivered.get(c, 0),
                "pending": pending.get(c, 0),
                "in_progress": in_progress.get(c, 0),
            }
            for c in sorted(all_clients)
        ]

    def generate_status_report_csv(
        self,
        report_date: date | str,
        client_name: Optional[str] = None,
    ) -> str:
        """Generate ClientStatusReport.csv: Client, Delivered Today, Pending, In Progress."""
        rows = self.get_daily_status_data(report_date, client_name)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["Client", "Delivered Today", "Pending", "In Progress"])
        for r in rows:
            w.writerow([r["client_name"], r["delivered_today"], r["pending"], r["in_progress"]])
        return buf.getvalue()

    # ---------- Module 6: Monthly Production Aggregator ----------

    def get_monthly_production_from_execution(
        self,
        month: str,
        client_name: Optional[str] = None,
    ) -> List[dict]:
        """MonthlyProduction from execution_logs (single source): client, task_type, analyst, total_count."""
        start, end = _month_range(month)
        start_dt = datetime.combine(start, datetime.min.time())
        end_dt = datetime.combine(end, datetime.min.time())
        q = (
            self.db.query(
                Task.client_name,
                Task.task_type,
                ExecutionLog.analyst_id,
                func.count(ExecutionLog.id).label("total_count"),
            )
            .join(ExecutionLog, ExecutionLog.task_id == Task.id)
            .filter(ExecutionLog.completed_at >= start_dt, ExecutionLog.completed_at < end_dt)
            .group_by(Task.client_name, Task.task_type, ExecutionLog.analyst_id)
        )
        if client_name:
            q = q.filter(Task.client_name.ilike(f"%{client_name}%"))
        rows = q.all()
        return [
            {"client": r.client_name, "task_type": r.task_type, "analyst_id": r.analyst_id, "total_count": r.total_count}
            for r in rows
        ]

    def get_monthly_production_data(
        self,
        month: str,
        client_name: Optional[str] = None,
        use_production_entries: bool = True,
        use_execution_logs: bool = False,
    ) -> List[dict]:
        """
        Consolidate production: by client, task type, analyst.
        use_execution_logs=True: from execution_logs (single source, replaces manual sheets).
        use_production_entries: from ProductionEntry; else from delivered Tasks.
        """
        if use_execution_logs:
            rows = self.get_monthly_production_from_execution(month, client_name)
            return [
                {"client_name": r["client"], "task_type": r["task_type"], "analyst_id": r["analyst_id"], "total": r["total_count"]}
                for r in rows
            ]
        start, end = _month_range(month)
        if use_production_entries:
            q = (
                self.db.query(
                    ProductionEntry.client_name,
                    ProductionEntry.task_type,
                    ProductionEntry.analyst_id,
                    func.sum(ProductionEntry.volume).label("total"),
                )
                .filter(ProductionEntry.entry_date >= start, ProductionEntry.entry_date < end)
                .group_by(ProductionEntry.client_name, ProductionEntry.task_type, ProductionEntry.analyst_id)
            )
            if client_name:
                q = q.filter(ProductionEntry.client_name.ilike(f"%{client_name}%"))
            rows = q.all()
            return [
                {"client_name": r.client_name, "task_type": r.task_type, "analyst_id": r.analyst_id, "total": r.total}
                for r in rows
            ]
        else:
            q = (
                self.db.query(
                    Task.client_name,
                    Task.task_type,
                    Task.assigned_to_id.label("analyst_id"),
                    func.count(Task.id).label("total"),
                )
                .filter(Task.status == TaskStatus.DELIVERED)
                .filter(Task.delivery_date >= datetime.combine(start, datetime.min.time()))
                .filter(Task.delivery_date < datetime.combine(end, datetime.min.time()))
                .group_by(Task.client_name, Task.task_type, Task.assigned_to_id)
            )
            if client_name:
                q = q.filter(Task.client_name.ilike(f"%{client_name}%"))
            rows = q.all()
            return [
                {"client_name": r.client_name, "task_type": r.task_type, "analyst_id": r.analyst_id, "total": r.total}
                for r in rows
            ]

    def generate_monthly_report_csv(
        self,
        month: str,
        client_name: Optional[str] = None,
        use_production_entries: bool = True,
    ) -> str:
        """Export monthly production to CSV (client, task_type, analyst_id, total)."""
        rows = self.get_monthly_production_data(month, client_name, use_production_entries)
        analysts = {a.id: (a.full_name or a.initials or str(a.id)) for a in self.db.query(Analyst).all()}
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["Client", "Task Type", "Analyst", "Total"])
        for r in rows:
            w.writerow([
                r["client_name"],
                r["task_type"],
                analysts.get(r["analyst_id"], r["analyst_id"]),
                r["total"],
            ])
        return buf.getvalue()
