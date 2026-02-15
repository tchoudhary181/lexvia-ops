"""
Dynamic HR dashboard generator: auto-detect analyst/task/date columns from any firm's Excel.
"""
from .aggregator import DashboardAggregator
from .column_detector import ColumnDetector
from .excel_loader import ExcelLoader
from .header_scanner import HeaderScanner
from .normalizer import TaskNormalizer
from .sheet_parser import parse_sheet
from .pipeline import run_from_uploads, get_csv_strings

__all__ = [
    "ExcelLoader",
    "ColumnDetector",
    "HeaderScanner",
    "TaskNormalizer",
    "DashboardAggregator",
    "parse_sheet",
    "run_from_uploads",
    "get_csv_strings",
]
