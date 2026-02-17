"""
Module 7 — HR Productivity Engine service.
Minutes = TaskCount × APT; Utilization = Minutes ÷ AvailableMinutes.
Generate HRDashboard.csv from production entries + APT mapping.
"""
import csv
import io
import logging
from datetime import datetime
from typing import List, Optional

from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models import ProductionEntry, Analyst, APTConfig

logger = logging.getLogger(__name__)


def _month_range(month: str):
    start = datetime.strptime(f"{month}-01", "%Y-%m-%d").date()
    if start.month == 12:
        end = start.replace(year=start.year + 1, month=1, day=1)
    else:
        end = start.replace(month=start.month + 1, day=1)
    return start, end


class HRDashboardService:
    """Compute productivity and export HRDashboard.csv."""

    def __init__(self, db: Session):
        self.db = db

    def get_productivity(
        self,
        month: str,
        minutes_per_day: int = 480,
        working_days: int = 22,
    ) -> List[dict]:
        """By analyst: total_volume, total_minutes (from APT), minutes_available, utilization_pct."""
        start, end = _month_range(month)
        apt_map = {a.task_type: a.minutes for a in self.db.query(APTConfig).all()}
        rows = (
            self.db.query(
                ProductionEntry.analyst_id,
                ProductionEntry.task_type,
                func.sum(ProductionEntry.volume).label("vol"),
            )
            .filter(ProductionEntry.entry_date >= start, ProductionEntry.entry_date < end)
            .group_by(ProductionEntry.analyst_id, ProductionEntry.task_type)
            .all()
        )
        by_analyst = {}
        for r in rows:
            mins = apt_map.get(r.task_type, 0) * (r.vol or 0)
            by_analyst.setdefault(r.analyst_id, {"volume": 0, "minutes": 0})
            by_analyst[r.analyst_id]["volume"] += r.vol or 0
            by_analyst[r.analyst_id]["minutes"] += mins
        available = minutes_per_day * working_days
        analysts = {a.id: (a.full_name or a.initials or str(a.id)) for a in self.db.query(Analyst).all()}
        return [
            {
                "analyst_id": aid,
                "analyst_name": analysts.get(aid, ""),
                "total_volume": d["volume"],
                "total_minutes": d["minutes"],
                "minutes_available": available,
                "utilization_pct": round(min((d["minutes"] / available * 100) if available else 0, 120), 1),
            }
            for aid, d in by_analyst.items()
        ]

    def generate_hr_dashboard_csv(
        self,
        month: str,
        minutes_per_day: int = 480,
        working_days: int = 22,
    ) -> str:
        """Generate HRDashboard.csv: Analyst, Total Volume, Total Minutes, Minutes Available, Utilization %."""
        rows = self.get_productivity(month, minutes_per_day, working_days)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["Analyst", "Total Volume", "Total Minutes", "Minutes Available", "Utilization %"])
        for r in rows:
            w.writerow([
                r["analyst_name"] or r["analyst_id"],
                r["total_volume"],
                r["total_minutes"],
                r["minutes_available"],
                r["utilization_pct"],
            ])
        return buf.getvalue()
