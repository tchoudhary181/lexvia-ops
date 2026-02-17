"""
Aggregates normalized records into analyst x task counts and totals.
"""
import logging
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

logger = logging.getLogger(__name__)


class DashboardAggregator:
    def __init__(self):
        self.dashboard: Dict[str, Dict[str, int]] = {}
        self.total_volume_per_analyst: Dict[str, int] = {}
        self.total_volume_per_task: Dict[str, int] = {}

    def add_records(self, records: List[Dict[str, Any]]) -> None:
        for r in records:
            analyst = (r.get("analyst") or "").strip()
            task = (r.get("task") or "").strip()
            if not analyst or not task:
                continue
            vol = r.get("volume", 1)
            if not isinstance(vol, (int, float)) or vol < 1:
                vol = 1
            vol = int(vol)
            self.dashboard.setdefault(analyst, {})
            self.dashboard[analyst][task] = self.dashboard[analyst].get(task, 0) + vol
            self.total_volume_per_analyst[analyst] = self.total_volume_per_analyst.get(analyst, 0) + vol
            self.total_volume_per_task[task] = self.total_volume_per_task.get(task, 0) + vol

    def get_aggregated_rows(self) -> List[Dict[str, Any]]:
        rows = []
        for analyst, tasks in sorted(self.dashboard.items()):
            for task, count in sorted(tasks.items()):
                rows.append({"Analyst": analyst, "Task": task, "Count": count})
        return rows

    def get_analyst_summary_rows(self) -> List[Dict[str, Any]]:
        return [{"Analyst": a, "Total Volume": v} for a, v in sorted(self.total_volume_per_analyst.items())]

    def get_pivot_df(self) -> pd.DataFrame:
        if not self.dashboard:
            return pd.DataFrame()
        return pd.DataFrame(self.dashboard).fillna(0).astype(int).T

    def get_employees_per_task(self) -> Dict[str, int]:
        """For each task type, count of distinct analysts (employees) who worked on it."""
        by_task: Dict[str, set] = {}
        for analyst, tasks in self.dashboard.items():
            for task in tasks:
                by_task.setdefault(task, set()).add(analyst)
        return {task: len(s) for task, s in by_task.items()}
