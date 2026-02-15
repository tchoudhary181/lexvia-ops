"""
Optional LLM-based column detection when keyword matching fails.

Set OPENAI_API_KEY in the environment to enable. When enabled, if the keyword
detector does not find analyst or task columns, we ask an LLM to pick which
header is "who did the work", "what task/activity", and "date" from the given
list of column names. No LLM dependency is required at install time; we use
openai only when this module is used and the key is set.

Usage: Call detect_columns_with_llm(headers) from ColumnDetector or pipeline
as a fallback when detect() returns missing analyst_col or task_col.
"""
import json
import logging
import os
from typing import List, Optional

logger = logging.getLogger(__name__)


def detect_columns_with_llm(headers: List[str]) -> Optional[dict]:
    """
    Use an LLM to identify analyst, task, and date columns from header names.
    Returns {"analyst_col": str|None, "task_col": str|None, "date_col": str|None}
    with values being the exact header string from the list, or None if not found.
    Returns None if LLM is not configured or the request fails.
    """
    api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get("LLM_API_KEY")
    if not api_key or not headers:
        return None
    headers_clean = [str(h).strip() for h in headers if h is not None and str(h).strip()]
    if not headers_clean:
        return None
    try:
        import openai
        client = openai.OpenAI(api_key=api_key)
        prompt = (
            "Given these column headers from a production/HR report spreadsheet, "
            "return a JSON object with exactly three keys: analyst_col, task_col, date_col. "
            "For each key use the exact header string that best matches, or null if none fit.\n"
            "- analyst_col: column that identifies WHO did the work (person name, initials, agent, owner).\n"
            "- task_col: column that identifies WHAT was done (task type, activity, status, matter, case, category).\n"
            "- date_col: column that contains a date (delivery, completed, etc.).\n"
            "Column headers: " + json.dumps(headers_clean) + "\n"
            "Reply with only the JSON object, no other text."
        )
        resp = client.chat.completions.create(
            model=os.environ.get("LLM_MODEL", "gpt-4o-mini"),
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        text = (resp.choices[0].message.content or "").strip()
        if not text:
            return None
        # Strip markdown code block if present
        if text.startswith("```"):
            text = text.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
        out = json.loads(text)
        result = {
            "analyst_col": out.get("analyst_col") if out.get("analyst_col") in headers_clean else None,
            "task_col": out.get("task_col") if out.get("task_col") in headers_clean else None,
            "date_col": out.get("date_col") if out.get("date_col") in headers_clean else None,
        }
        logger.info("LLM column detection: %s", result)
        return result
    except Exception as e:
        logger.warning("LLM column detection failed: %s", e)
        return None
