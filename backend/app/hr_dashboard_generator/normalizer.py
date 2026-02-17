"""
Normalizes sheet rows into records: one record per report row with all columns (except comment) for DB storage.
Yields: firm_name, source_file, date, analyst, task, volume, row_data (all columns except comment/comments/notes/remarks).
"""
import logging
from datetime import date, datetime
from typing import Any, Dict, Iterator, List, Optional

import pandas as pd

logger = logging.getLogger(__name__)

# Column names to exclude from stored report data (case-insensitive match)
EXCLUDE_FROM_STORAGE = ("comment", "comments", "notes", "remarks")


def _serialize_value(v: Any) -> Any:
    """Make value JSON-serializable for extra_data."""
    if pd.isna(v):
        return None
    if isinstance(v, (datetime, pd.Timestamp)):
        return v.isoformat()[:10] if hasattr(v, "date") else str(v)[:10]
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, (int, float)):
        return int(v) if isinstance(v, float) and v == int(v) else v
    return str(v).strip() if isinstance(v, str) else str(v)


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
        sheet_name: str = "",
        default_task_type: Optional[str] = None,
    ) -> Iterator[Dict[str, Any]]:
        analyst_col = column_mapping.get("analyst_col")
        task_col = column_mapping.get("task_col")
        date_col = column_mapping.get("date_col")
        if not analyst_col:
            return
        # Match column names flexibly (strip) in case Excel has extra spaces
        def _resolve_col(name: Optional[str], columns: List[Any]) -> Optional[str]:
            if not name:
                return None
            name = str(name).strip()
            for c in columns:
                if str(c).strip() == name:
                    return c
            return name if name in columns else None
        analyst_col = _resolve_col(analyst_col, list(df.columns)) or (analyst_col if analyst_col in df.columns else None)
        if not analyst_col:
            return
        if task_col:
            task_col = _resolve_col(task_col, list(df.columns)) or (task_col if task_col in df.columns else None)
        if not task_col and not default_task_type:
            return
        count_col = self._find_count_column(list(df.columns))
        exclude_lower = {s.lower() for s in EXCLUDE_FROM_STORAGE}
        for _, row in df.iterrows():
            analyst_val = row.get(analyst_col)
            task_val = row.get(task_col) if task_col else default_task_type
            if pd.isna(analyst_val):
                continue
            analyst = str(analyst_val).strip()
            # Use default_task_type when task column is missing, NaN, or empty string
            if task_val is None or (isinstance(task_val, float) and pd.isna(task_val)) or (isinstance(task_val, str) and not str(task_val).strip()):
                task = (default_task_type or "").strip()
            else:
                task = str(task_val).strip()
            if not analyst:
                continue
            if not task:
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
                volume = max(1, int(float(row.get(count_col)))) if count_col and count_col in df.columns and pd.notna(row.get(count_col)) else 1
            except (ValueError, TypeError):
                volume = 1
            # All columns except comment-like and date columns -> row_data for DB storage (dates live in entry_date only)
            row_data: Dict[str, Any] = {}
            date_col_lower = (date_col or "").strip().lower()
            for col in df.columns:
                if not col:
                    continue
                col_lower = str(col).strip().lower()
                if col_lower in exclude_lower:
                    continue
                if col_lower == date_col_lower or "date" in col_lower:
                    continue
                row_data[str(col).strip() or col] = _serialize_value(row.get(col))
            yield {
                "firm_name": firm_name,
                "source_file": source_file,
                "sheet_name": sheet_name,
                "date": date_val,
                "analyst": analyst,
                "task": task,
                "volume": volume,
                "row_data": row_data,
            }
