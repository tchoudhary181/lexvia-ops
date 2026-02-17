"""
Pipeline: run generator on uploaded files; return aggregator and CSV strings.
Uses SheetParser (header row discovery + column detection) for robust extraction.
"""
import io
import logging
from typing import List, Optional, Tuple

import pandas as pd

from .aggregator import DashboardAggregator
from .column_detector import ColumnDetector
from .excel_loader import ExcelLoader
from .normalizer import TaskNormalizer
from .sheet_parser import parse_sheet

logger = logging.getLogger(__name__)


def _try_sheet_with_parser(
    content: bytes,
    sheet_name: str,
    source_file: str,
    firm_name: str,
    detector: ColumnDetector,
    normalizer: TaskNormalizer,
    use_llm_fallback: bool = True,
) -> Tuple[Optional[dict], List[dict], Optional[str]]:
    """
    Parse sheet with SheetParser (header discovery + column detection).
    Returns (mapping, records, diagnostic).
    """
    df, mapping, header_row_idx, parse_error = parse_sheet(
        content, sheet_name, source_file, firm_name,
        column_detector=detector,
    )
    if parse_error and df is None:
        return None, [], f"Sheet '{sheet_name}': {parse_error}"

    if df is None or mapping is None:
        return None, [], f"Sheet '{sheet_name}': could not parse"

    if not mapping.get("analyst_col") or not mapping.get("task_col"):
        if use_llm_fallback:
            try:
                from .llm_column_detector import detect_columns_with_llm
                llm_result = detect_columns_with_llm(list(df.columns))
                if llm_result:
                    mapping["analyst_col"] = mapping.get("analyst_col") or llm_result.get("analyst_col")
                    mapping["task_col"] = mapping.get("task_col") or llm_result.get("task_col")
                    mapping["date_col"] = mapping.get("date_col") or llm_result.get("date_col")
            except Exception as e:
                logger.debug("LLM fallback skipped or failed: %s", e)

    # Use sheet name as task type when no task column or only "Status" (e.g. "Delivered") so rows differ by analyst
    task_col_raw = mapping.get("task_col")
    use_sheet_as_task = not task_col_raw or (str(task_col_raw).strip().lower() == "status")
    if use_sheet_as_task and task_col_raw:
        mapping["task_col"] = None  # ignore Status column; use sheet name
    default_task = sheet_name if use_sheet_as_task else None

    # If still no analyst column, pick first column whose header looks like "Done By" / "Completed By" / "Analyst" / "Owner"
    if not mapping.get("analyst_col") and df is not None and not df.empty:
        for col in df.columns:
            c = str(col).strip().lower()
            c = " ".join(c.split())  # collapse spaces
            if not c or "unnamed" in c:
                continue
            # Prefer "who did the work" over "who assigned"
            if "done by" in c or "completed by" in c or "performed by" in c:
                mapping["analyst_col"] = col
                logger.info("Pipeline fallback: analyst column = %r", col)
                break
            if c in ("analyst", "owner", "agent", "initials") or (c.endswith(" by") and "assigned" not in c):
                mapping["analyst_col"] = col
                logger.info("Pipeline fallback: analyst column = %r", col)
                break

    if mapping.get("analyst_col") and (mapping.get("task_col") or default_task):
        records = list(normalizer.normalize(df, mapping, source_file, firm_name, sheet_name, default_task_type=default_task))
        if records:
            logger.info("Detected header row: %s | Detected analyst column: %s | Detected task column: %s", header_row_idx, mapping["analyst_col"], mapping["task_col"])
            return mapping, records, None
        diag = f"Sheet '{sheet_name}': found columns '{mapping['analyst_col']}' and '{mapping['task_col']}' but no rows with both values filled."
        return mapping, [], diag

    header_preview = ", ".join(str(h)[:20] for h in list(df.columns)[:12])
    if len(df.columns) > 12:
        header_preview += ", ..."
    missing = []
    if not mapping.get("analyst_col"):
        missing.append("analyst")
    if not mapping.get("task_col"):
        missing.append("task")
    diag = f"Sheet '{sheet_name}': columns [{header_preview}]. Missing: {', '.join(missing)}."
    return mapping, [], diag


def run_from_uploads(
    uploaded_files: List[Tuple[str, bytes]],
    export_pivot: bool = True,
) -> Tuple[Optional[DashboardAggregator], List[dict], str]:
    """
    Process uploaded Excel files; return (aggregator, all_records, message).
    Uses header row discovery (first 10 rows) and confidence-based column detection.
    """
    loader = ExcelLoader(firm_name_from_filename=True)
    detector = ColumnDetector()
    normalizer = TaskNormalizer()
    aggregator = DashboardAggregator()
    all_records = []
    sheets_processed = 0
    diagnostics = []

    for filename, content in uploaded_files:
        if not (filename or "").lower().endswith((".xlsx", ".xls")):
            continue
        xl = None
        open_error = None
        try:
            xl = pd.ExcelFile(io.BytesIO(content), engine="openpyxl")
        except Exception as e:
            open_error = e
            logger.warning("Failed to open %s with openpyxl: %s", filename, e)
        if xl is None and (filename or "").lower().endswith(".xls"):
            try:
                xl = pd.ExcelFile(io.BytesIO(content), engine="xlrd")
            except ImportError:
                pass
            except Exception as e2:
                open_error = e2
                logger.warning("Failed to open %s with xlrd: %s", filename, e2)
        if xl is None:
            err_msg = (str(open_error).strip() if open_error else "Could not read this file")
            diagnostics.append(f"{filename}: could not open workbook — {err_msg}")
            continue

        firm_name = loader._firm_name_from_path(filename)
        for sheet_name in xl.sheet_names:
            mapping, records, diag = _try_sheet_with_parser(
                content, sheet_name, filename, firm_name,
                detector, normalizer,
            )
            if records:
                sheets_processed += 1
                all_records.extend(records)
            elif diag:
                diagnostics.append(f"{filename} — {diag}")

    if not all_records:
        base = "No records extracted from any sheet."
        if diagnostics:
            base += " " + " ".join(diagnostics[:5])
            if len(diagnostics) > 5:
                base += f" ({len(diagnostics) - 5} more sheet(s) skipped.)"
        else:
            base += " Ensure at least one sheet has a header row with analyst and task columns."
        return None, [], base

    aggregator.add_records(all_records)
    msg = f"Processed {len(all_records)} records from {sheets_processed} sheet(s) across {len(uploaded_files)} file(s)."
    return aggregator, all_records, msg


def get_csv_strings(aggregator: DashboardAggregator, export_pivot: bool = True) -> dict:
    """Return aggregated, analyst_summary, and pivot CSV as strings."""
    agg_rows = aggregator.get_aggregated_rows()
    sum_rows = aggregator.get_analyst_summary_rows()
    buf_agg = io.StringIO()
    buf_sum = io.StringIO()
    if agg_rows:
        pd.DataFrame(agg_rows).to_csv(buf_agg, index=False)
    if sum_rows:
        pd.DataFrame(sum_rows).to_csv(buf_sum, index=False)
    pivot_str = ""
    if export_pivot:
        piv = aggregator.get_pivot_df()
        if not piv.empty:
            buf = io.StringIO()
            piv.to_csv(buf)
            pivot_str = buf.getvalue()
    return {"aggregated": buf_agg.getvalue(), "analyst_summary": buf_sum.getvalue(), "pivot": pivot_str}
