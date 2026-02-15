"""
SheetParser: raw sheet loading + header row discovery + column detection.
Handles merged cells (via pandas), ignores formatting rows, works with multiple sheets.
"""
import io
import logging
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from .column_detector import ColumnDetector
from .header_scanner import HeaderScanner

logger = logging.getLogger(__name__)

# Max rows to scan for header (Step 1)
HEADER_SCAN_ROWS = 10


def _sheet_to_raw_rows(content: bytes, sheet_name: str, filename: str) -> Optional[List[List[Any]]]:
    """
    Load one sheet with NO header assumption; return first HEADER_SCAN_ROWS+100 as list of rows.
    Merged cells: pandas typically keeps first cell value, others NaN; we pass through.
    """
    try:
        xl = pd.ExcelFile(io.BytesIO(content), engine="openpyxl")
    except Exception as e:
        logger.warning("Failed to open Excel %s: %s", filename, e)
        return None
    if sheet_name not in xl.sheet_names:
        return None
    try:
        # header=None so columns are 0,1,2,...; we get raw rows
        df_raw = pd.read_excel(xl, sheet_name=sheet_name, header=None)
    except Exception as e:
        logger.warning("Skip sheet '%s' in %s: %s", sheet_name, filename, e)
        return None
    if df_raw.empty or len(df_raw) < 2:
        return None
    # Convert to list of lists (stringify for scanner)
    n_rows = min(len(df_raw), HEADER_SCAN_ROWS + 500)
    raw_rows = []
    for r in range(n_rows):
        row = []
        for c in range(len(df_raw.columns)):
            val = df_raw.iloc[r, c]
            row.append(val)
        raw_rows.append(row)
    return raw_rows


def parse_sheet(
    content: bytes,
    sheet_name: str,
    filename: str,
    firm_name: str,
    header_scanner: Optional[HeaderScanner] = None,
    column_detector: Optional[ColumnDetector] = None,
) -> Tuple[Optional[pd.DataFrame], Optional[Dict[str, Optional[str]]], int, Optional[str]]:
    """
    Parse one sheet: discover header row, build DataFrame, detect columns.
    Returns: (df, mapping, header_row_index, error_message).
    If failed: df is None, error_message set. On success error_message is None.
    """
    raw_rows = _sheet_to_raw_rows(content, sheet_name, filename)
    if not raw_rows or len(raw_rows) < 2:
        return None, None, 0, "Sheet empty or too few rows"

    scanner = header_scanner or HeaderScanner(max_rows=HEADER_SCAN_ROWS)
    detector = column_detector or ColumnDetector()

    # Step 1: Header row discovery
    header_row_idx, headers = scanner.find_header_row(raw_rows)
    if not headers or all(not str(h).strip() or str(h).startswith("Unnamed") for h in headers):
        return None, None, 0, "No header row found"

    # Build DataFrame: data starts at header_row_idx + 1
    try:
        df_full = pd.read_excel(io.BytesIO(content), sheet_name=sheet_name, header=None, engine="openpyxl")
    except Exception as e:
        return None, None, 0, str(e)

    # Set column names from discovered header; data rows below
    n_cols = min(len(headers), len(df_full.columns))
    col_names = list(headers[:n_cols])
    # Pad if we have more columns than headers
    for j in range(len(col_names), len(df_full.columns)):
        col_names.append(f"Unnamed_{j}")

    df = df_full.iloc[header_row_idx + 1 :].copy()
    df.columns = [col_names[i] if i < len(col_names) else f"Unnamed_{i}" for i in range(len(df.columns))]
    df = df.reset_index(drop=True)

    # Drop completely empty rows (formatting rows)
    df = df.replace("", pd.NA).dropna(how="all").reset_index(drop=True)
    if df.empty:
        return None, None, header_row_idx, "No data rows after header"

    # Step 2 & 3: Column detection with confidence scoring; Step 4 fallbacks
    mapping = detector.detect(list(df.columns), df=df)

    if not mapping.get("analyst_col") or not mapping.get("task_col"):
        return df, mapping, header_row_idx, None  # Caller can still try to use or report

    logger.info("SheetParser: sheet=%s header_row=%s analyst=%s task=%s", sheet_name, header_row_idx, mapping["analyst_col"], mapping["task_col"])
    return df, mapping, header_row_idx, None
