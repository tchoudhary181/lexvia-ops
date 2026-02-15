"""
Header row discovery: do not assume row 1 is header.
Scans first N rows and picks the row with highest keyword match score.
"""
import logging
import math
import re
from typing import List, Tuple

logger = logging.getLogger(__name__)

# Keywords that suggest a cell is part of a header row (analyst/task/date column titles)
ANALYST_HEADER_KEYWORDS = [
    "analyst", "agent", "owner", "completed by", "assigned to", "assigned by",
    "initial", "initials", "user", "handler", "processed by", "request assigned",
]
TASK_HEADER_KEYWORDS = [
    "task", "activity", "process", "job type", "job", "category", "tab",
    "document type", "work type", "matter", "case", "status", "type",
]
DATE_HEADER_KEYWORDS = [
    "date", "incoming date", "delivery date", "completed date",
]

# Combined for scoring a row: more matches = more likely to be header row
ALL_HEADER_KEYWORDS = list(
    set(ANALYST_HEADER_KEYWORDS + TASK_HEADER_KEYWORDS + DATE_HEADER_KEYWORDS)
)


def _normalize(s: str) -> str:
    """Lowercase, strip, remove punctuation for matching."""
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return ""
    s = str(s).strip().lower()
    s = re.sub(r"[^\w\s]", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _cell_matches_keywords(normalized_cell: str, keywords: List[str]) -> int:
    """Return number of keywords that appear in the cell (partial match)."""
    if not normalized_cell or normalized_cell in ("nan", "unnamed"):
        return 0
    count = 0
    for kw in keywords:
        if kw in normalized_cell or normalized_cell in kw:
            count += 1
    return count


def score_row_as_header(row_cells: List[str], keywords: List[str]) -> int:
    """
    Score a row as candidate header: sum over cells of keyword matches.
    Higher = more cells look like column titles (analyst/task/date etc.).
    """
    total = 0
    for cell in row_cells:
        norm = _normalize(str(cell) if cell is not None else "")
        if norm in ("nan", "unnamed") or norm.startswith("unnamed"):
            continue
        total += _cell_matches_keywords(norm, keywords)
    return total


class HeaderScanner:
    """
    Scans the first max_rows of a sheet to find the best header row.
    Does NOT assume row 0 is the header.
    """

    def __init__(
        self,
        max_rows: int = 10,
        keywords: List[str] = None,
    ):
        self.max_rows = max_rows
        self.keywords = keywords or ALL_HEADER_KEYWORDS

    def find_header_row(self, raw_rows: List[List[str]]) -> Tuple[int, List[str]]:
        """
        Find the row index (in raw_rows) with highest header score, and return
        that row's cells as the header list (normalized for display: strip, preserve case).
        raw_rows: list of rows, each row is list of cell values (strings or mixed).
        Returns: (header_row_index, list of header strings for that row).
        """
        if not raw_rows:
            return 0, []

        n = min(self.max_rows, len(raw_rows))
        best_idx = 0
        best_score = -1

        for row_idx in range(n):
            row = raw_rows[row_idx]
            cells = [str(c).strip() if c is not None and (not isinstance(c, float) or not math.isnan(c)) else "" for c in row]
            # Skip rows that look like all numbers or empty (formatting rows)
            non_empty = [c for c in cells if c and not c.replace(".", "").replace("-", "").isdigit()]
            if len(non_empty) < 2:
                continue
            score = score_row_as_header(cells, self.keywords)
            if score > best_score:
                best_score = score
                best_idx = row_idx

        header_row = raw_rows[best_idx]
        headers = []
        for c in header_row:
            if c is None or (isinstance(c, float) and math.isnan(c)):
                headers.append(f"Unnamed_{len(headers)}")
            else:
                h = str(c).strip()
                if not h or h.lower() in ("nan", "unnamed"):
                    headers.append(f"Unnamed_{len(headers)}")
                else:
                    headers.append(h)

        logger.info("Detected header row: %s (score=%s)", best_idx, best_score)
        return best_idx, headers
