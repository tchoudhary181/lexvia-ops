"""
Robust column detection for production reports.
Uses normalized headers, confidence scoring, and fallback heuristics.
"""
import logging
import re
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

logger = logging.getLogger(__name__)

# Who did the work (analyst). Prefer "Done By" / "Completed By" over "Task Assigned by".
ANALYST_KEYWORDS = [
    "analyst", "agent", "owner", "completed by", "done by", "performed by",
    "initial", "initials", "user", "handler", "processed by", "request assigned",
    "assigned to", "assigned by",
]
# Columns that are "who assigned" the task, not "who did" it — exclude from analyst so "Done By" wins
ANALYST_EXCLUDE_HEADERS = [
    "task assigned by", "assigned by", "task assigned",
]
# Task = type of work (Indexing, Coding, etc.). Exclude "matter"/"case" so Matter Name column is not used as task.
TASK_KEYWORDS = [
    "task", "activity", "process", "job type", "job", "category", "tab",
    "document type", "work type", "status", "type",
]
# Headers that suggest a column is matter/case name (person or case name), not task type — exclude from task scoring
TASK_EXCLUDE_HEADERS = [
    "matter", "case", "matter name", "case name", "case number", "matter number",
    "attorney", "paralegal", "lead attorney", "client matter",
]
DATE_KEYWORDS = [
    "date", "incoming date", "delivery date", "completed date",
    "delivery", "completed",
]


def _normalize_header(h: Any) -> str:
    """Lowercase, strip, remove punctuation."""
    if h is None:
        return ""
    s = str(h).strip().lower()
    s = re.sub(r"[^\w\s]", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _score_column(normalized: str, keywords: List[str], exclude_if_contains: Optional[List[str]] = None) -> int:
    """
    Confidence score for a header belonging to a role.
    +1 per keyword that appears in the header (partial match).
    """
    if not normalized or normalized in ("nan", "unnamed") or normalized.startswith("unnamed"):
        return 0
    if exclude_if_contains:
        for bad in exclude_if_contains:
            if bad in normalized:
                return 0
    score = 0
    for kw in keywords:
        if kw in normalized or normalized in kw:
            score += 1
    return score


class ColumnDetector:
    """
    Detects analyst, task, and date columns via keyword scoring and fallbacks.
    """

    def __init__(
        self,
        analyst_keywords: Optional[List[str]] = None,
        task_keywords: Optional[List[str]] = None,
        date_keywords: Optional[List[str]] = None,
    ):
        self.analyst_keywords = analyst_keywords or ANALYST_KEYWORDS
        self.task_keywords = task_keywords or TASK_KEYWORDS
        self.date_keywords = date_keywords or DATE_KEYWORDS

    def detect(self, headers: List[Any], df: Optional[Any] = None) -> Dict[str, Optional[str]]:
        """
        Detect analyst_col, task_col, date_col from header list.
        If df is provided, fallback detection can use column value patterns.
        """
        if not headers:
            return {"analyst_col": None, "task_col": None, "date_col": None}

        normalized = []
        for i, h in enumerate(headers):
            raw = str(h).strip() if h is not None else ""
            norm = _normalize_header(h)
            normalized.append((i, raw, norm))

        # Step 2 & 3: Score each column per role, pick best (task: exclude matter/case name columns)
        date_col = self._best_column(normalized, self.date_keywords, "date", exclude=None)
        analyst_col = self._best_analyst_column(normalized, date_col)
        task_col = self._best_task_column(normalized)

        result = {
            "analyst_col": normalized[analyst_col][1] if analyst_col is not None else None,
            "task_col": normalized[task_col][1] if task_col is not None else None,
            "date_col": normalized[date_col][1] if date_col is not None else None,
        }

        # Step 4: Fallbacks if still missing
        if not result["analyst_col"]:
            # Prefer "Done By" / "Completed By" by name when main detection found nothing (e.g. all excluded)
            for i, raw, norm in normalized:
                if raw and ("done by" in norm or "completed by" in norm):
                    result["analyst_col"] = raw
                    logger.info("Fallback detection: analyst column = %s (done by / completed by)", result["analyst_col"])
                    break
        if df is not None and isinstance(df, pd.DataFrame):
            if not result["task_col"]:
                fallback = self._fallback_task_column(df, normalized)
                if fallback is not None:
                    result["task_col"] = fallback
                    logger.info("Fallback detection: task column = %s (categorical)", result["task_col"])
            if not result["analyst_col"]:
                fallback = self._fallback_analyst_column(df, normalized)
                if fallback is not None:
                    result["analyst_col"] = fallback
                    logger.info("Fallback detection: analyst column = %s (repeated names/initials)", result["analyst_col"])

        # Step 5: Logging
        logger.info(
            "Detected analyst column: %s | Detected task column: %s | Detected date column: %s",
            result["analyst_col"],
            result["task_col"],
            result["date_col"],
        )
        return result

    def _best_column(
        self,
        normalized: List[Tuple[int, str, str]],
        keywords: List[str],
        role: str,
        exclude: Optional[set] = None,
    ) -> Optional[int]:
        """Pick column index with highest score for this role."""
        exclude = exclude or set()
        best_idx = None
        best_score = -1
        for i, raw, norm in normalized:
            if i in exclude or not raw:
                continue
            score = _score_column(norm, keywords)
            if score > best_score:
                best_score = score
                best_idx = i
        return best_idx

    def _best_analyst_column(
        self,
        normalized: List[Tuple[int, str, str]],
        date_col_index: Optional[int],
    ) -> Optional[int]:
        """Analyst column: exclude date-like columns and 'Task Assigned by' (prefer Done By / who did the work)."""
        exclude = {date_col_index} if date_col_index is not None else set()
        for i, raw, norm in normalized:
            if i in exclude or not raw:
                continue
            if "date" in norm:
                exclude.add(i)
            for bad in ANALYST_EXCLUDE_HEADERS:
                if bad in norm or norm in bad:
                    exclude.add(i)
                    break
        return self._best_column(normalized, self.analyst_keywords, "analyst", exclude=exclude)

    def _best_task_column(self, normalized: List[Tuple[int, str, str]]) -> Optional[int]:
        """Task column: prefer task/activity/category; exclude matter name / case name columns."""
        exclude = set()
        for i, raw, norm in normalized:
            if not raw or not norm:
                continue
            for bad in TASK_EXCLUDE_HEADERS:
                if bad in norm or norm in bad:
                    exclude.add(i)
                    break
        return self._best_column(normalized, self.task_keywords, "task", exclude=exclude)

    def _fallback_task_column(self, df: pd.DataFrame, normalized: List[Tuple[int, str, str]]) -> Optional[str]:
        """
        If no task column found: pick column with repeated categorical values
        (2 to 500 unique, many rows filled). Prefer columns that look like labels.
        """
        best_col = None
        best_score = -1.0
        for i, raw, norm in normalized:
            if not raw or raw not in df.columns:
                continue
            s = df[raw].dropna().astype(str).str.strip()
            s = s[s != ""]
            if len(s) < 3:
                continue
            n_unique = s.nunique()
            fill_ratio = len(s) / len(df) if len(df) else 0
            # Categorical: moderate number of unique values, high fill
            if 2 <= n_unique <= 500 and fill_ratio >= 0.1:
                # Prefer columns that look like categories (not numbers)
                non_numeric = s.str.replace(r"[\d.\-]", "", regex=True).str.len()
                if non_numeric.mean() >= 2:  # at least some text
                    score = min(n_unique, 100) * fill_ratio
                    if score > best_score:
                        best_score = score
                        best_col = raw
        return best_col

    def _fallback_analyst_column(self, df: pd.DataFrame, normalized: List[Tuple[int, str, str]]) -> Optional[str]:
        """
        If no analyst column: pick column with repeated short strings (initials/names).
        Many unique values but repeated (e.g. same analyst many rows).
        """
        best_col = None
        best_score = -1.0
        for i, raw, norm in normalized:
            if not raw or raw not in df.columns:
                continue
            s = df[raw].dropna().astype(str).str.strip()
            s = s[s != ""]
            if len(s) < 3:
                continue
            n_unique = s.nunique()
            fill_ratio = len(s) / len(df) if len(df) else 0
            avg_len = s.str.len().mean()
            # Names/initials: 2–100 unique, short strings, high fill
            if 2 <= n_unique <= 200 and 1 <= avg_len <= 50 and fill_ratio >= 0.1:
                score = fill_ratio * (50 - min(avg_len, 20))
                if score > best_score:
                    best_score = score
                    best_col = raw
        return best_col
