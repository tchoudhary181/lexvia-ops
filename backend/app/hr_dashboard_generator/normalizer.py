"""
Normalizes sheet rows into records: firm_name, source_file, date, analyst, task.
"""
import logging
from datetime import datetime
from typing import Any, Dict, Iterator, List, Optional

import pandas as pd

logger = logging.getLogger(__name__)


class TaskNormalizer:
    def __init__(self, count_keywords: Optional[List[str]] = None):
        self.count_keywords = count_keywords or ["count", "volume", "quantity", "qty", "number"]

    def _find_count_column(self, columns: list) -> Optional[str]:
        lower = [str(c).lower() for c in columns]
        for kw in self.count_keywords:
            for i, col in enumerate(columns):
                if kw in lower[i] and "date" not in lower[i]:
                    return str(col).strip()
        return None

    def normalize(
        self,
        df: pd.DataFrame,
        column_mapping: Dict[str, Optional[str]],
        source_file: str,
        firm_name: str,
    ) -> Iterator[Dict[str, Any]]:
        analyst_col = column_mapping.get("analyst_col")
        task_col = column_mapping.get("task_col")
        date_col = column_mapping.get("date_col")
        if not analyst_col or not task_col:
            return
        if analyst_col not in df.columns or task_col not in df.columns:
            return
        count_col = self._find_count_column(list(df.columns))
        for _, row in df.iterrows():
            analyst_val = row.get(analyst_col)
            task_val = row.get(task_col)
            if pd.isna(analyst_val) or pd.isna(task_val):
                continue
            analyst = str(analyst_val).strip()
            task = str(task_val).strip()
            if not analyst or not task:
                continue
            date_val = ""
            if date_col and date_col in df.columns:
                v = row.get(date_col)
                if pd.notna(v):
                    if isinstance(v, datetime):
                        date_val = v.date().isoformat()
                    else:
                        try:
                            dt = pd.to_datetime(v, errors="coerce")
                            if pd.notna(dt):
                                date_val = dt.isoformat()[:10]
                        except Exception:
                            date_val = str(v)[:10]
            try:
                count = max(1, int(float(row.get(count_col)))) if count_col and count_col in df.columns and pd.notna(row.get(count_col)) else 1
            except (ValueError, TypeError):
                count = 1
            for _ in range(count):
                yield {"firm_name": firm_name, "source_file": source_file, "date": date_val, "analyst": analyst, "task": task}
