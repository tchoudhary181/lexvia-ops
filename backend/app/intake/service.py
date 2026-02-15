"""
Module 1 — Task Intake Engine service.
File ingestion, schema detection (via hr_dashboard_generator), normalization, deduplication.
"""
import io
import logging
from datetime import date, datetime
from typing import List, Tuple, Any

import pandas as pd

from app.models import TaskSource
from app.intake.repository import TaskIntakeRepository
from app.hr_dashboard_generator import run_from_uploads

logger = logging.getLogger(__name__)


def _records_to_task_dicts(records: List[dict], source_tag: TaskSource) -> List[dict]:
    """Map pipeline records { firm_name, date, analyst, task, matter_name? } to Task intake dicts."""
    out = []
    for r in records:
        client_name = (r.get("firm_name") or r.get("client_name") or "").strip() or "Unknown"
        matter_name = (r.get("matter_name") or "").strip() or ""
        task_type = (r.get("task") or r.get("task_type") or "").strip() or "Other"
        date_val = r.get("date")
        date_received = None
        if date_val:
            if isinstance(date_val, date):
                date_received = date_val
            elif isinstance(date_val, str) and len(date_val) >= 10:
                try:
                    date_received = datetime.fromisoformat(date_val[:10].replace("Z", "")).date()
                except ValueError:
                    try:
                        date_received = datetime.strptime(date_val[:10], "%Y-%m-%d").date()
                    except ValueError:
                        pass
        out.append({
            "client_name": client_name,
            "matter_name": matter_name,
            "task_type": task_type,
            "task_name": task_type,
            "date_received": date_received,
        })
    return out


class IntakeService:
    """
    Task Intake Engine: ingest Excel/CSV files, normalize, deduplicate, insert into tasks.
    """

    def __init__(self, db):
        self.repo = TaskIntakeRepository(db)

    def ingest_uploaded_files(
        self,
        uploaded_files: List[Tuple[str, bytes]],
        source: TaskSource = TaskSource.CRON,
        deduplicate: bool = True,
    ) -> dict:
        """
        Process uploaded Excel files (cron reports), normalize to task records, deduplicate, insert.
        Returns dict: inserted, skipped, total_records, message, diagnostics.
        """
        if not uploaded_files:
            return {
                "inserted": 0,
                "skipped": 0,
                "total_records": 0,
                "message": "No files provided.",
                "diagnostics": [],
            }

        aggregator, all_records, message = run_from_uploads(
            [(fn, content) for fn, content in uploaded_files],
            export_pivot=True,
        )

        if not all_records:
            return {
                "inserted": 0,
                "skipped": 0,
                "total_records": 0,
                "message": message,
                "diagnostics": [message],
            }

        task_dicts = _records_to_task_dicts(all_records, source)
        inserted, skipped = self.repo.insert_tasks(task_dicts, source=source, deduplicate=deduplicate)

        return {
            "inserted": inserted,
            "skipped": skipped,
            "total_records": len(task_dicts),
            "message": f"Intake complete. Inserted {inserted} tasks, skipped {skipped} duplicates. {message}",
            "diagnostics": [],
        }
