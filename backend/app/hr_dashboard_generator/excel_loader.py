"""
Loads Excel from file paths or in-memory bytes (uploads).
"""
import io
import logging
import os
from pathlib import Path
from typing import Iterator, List, Optional, Tuple

import pandas as pd

logger = logging.getLogger(__name__)


class ExcelLoader:
    def __init__(self, firm_name_from_filename: bool = True):
        self.firm_name_from_filename = firm_name_from_filename

    @staticmethod
    def _firm_name_from_path(file_path: str) -> str:
        base = os.path.basename(file_path)
        name, _ = os.path.splitext(base)
        return name.strip() or "Unknown"

    def load_from_bytes(
        self,
        content: bytes,
        filename: str,
        firm_name: Optional[str] = None,
        header_row: int = 0,
    ) -> Iterator[Tuple[pd.DataFrame, str, str, str]]:
        """Load one Excel from bytes; yield (df, sheet_name, source_file, firm_name) per sheet.
        header_row=0 uses first row as header; header_row=1 uses second row (for title rows)."""
        firm = firm_name or (self._firm_name_from_path(filename) if self.firm_name_from_filename else "Unknown")
        try:
            xl = pd.ExcelFile(io.BytesIO(content), engine="openpyxl")
        except Exception as e:
            logger.exception("Failed to open Excel %s: %s", filename, e)
            return
        for sheet_name in xl.sheet_names:
            try:
                df = pd.read_excel(xl, sheet_name=sheet_name, header=header_row)
            except Exception as e:
                logger.warning("Skip sheet '%s' in %s: %s", sheet_name, filename, e)
                continue
            if df.empty or len(df.columns) == 0:
                continue
            df.columns = [str(c).strip() if pd.notna(c) else "" for c in df.columns]
            yield df, sheet_name, filename, firm
