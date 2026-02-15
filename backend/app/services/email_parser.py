"""
Cron / client email parser for task intake.
Fetches mail via IMAP, parses CSV attachments or body text into task rows.
Configure IMAP_HOST, IMAP_USER, IMAP_PASSWORD (and optionally IMAP_FOLDER) in .env.
"""
import csv
import email
import imaplib
import re
from email import policy
from io import StringIO
from typing import Any, List, Optional

from app.config import settings


def _parse_csv_text(text: str) -> List[List[str]]:
    """Parse CSV string into rows (handles quoted fields)."""
    rows: List[List[str]] = []
    for row in csv.reader(StringIO(text.strip()), delimiter=",", quotechar='"'):
        rows.append([c.strip() for c in row])
    return rows


def _normalize_header(h: str) -> str:
    return (h or "").strip().lower()


def _col_index(headers: List[str], *names: str) -> int:
    for n in names:
        for i, h in enumerate(headers):
            if n in _normalize_header(h):
                return i
    return -1


def _rows_to_tasks(rows: List[List[str]]) -> List[dict]:
    """Convert parsed rows to task dicts. First row can be header."""
    if not rows:
        return []
    first = [str(c).strip() for c in rows[0]]
    looks_like_header = any(
        re.search(r"client|task|matter|due|file|index", _normalize_header(first[j]), re.I)
        for j in range(min(4, len(first)))
    )
    data_rows = rows[1:] if looks_like_header else rows
    headers = first if looks_like_header else None
    tasks: List[dict] = []
    def cell(row_cells: List[str], idx: int, default: str = "") -> str:
        return row_cells[idx] if len(row_cells) > idx else default

    for row in data_rows:
        cells = [str(c).strip() for c in row]
        if not cells:
            continue
        ci_client = _col_index(first, "client", "client's name", "client name") if headers else -1
        ci_type = _col_index(first, "task type", "type") if headers else -1
        ci_name = _col_index(first, "task name", "matter name", "description", "file #", "index #") if headers else -1
        ci_due = _col_index(first, "due date", "due") if headers else -1
        client = cell(cells, ci_client) if ci_client >= 0 else cell(cells, 0)
        if not client:
            client = cell(cells, 0)
        task_type = cell(cells, ci_type) if ci_type >= 0 else cell(cells, 1)
        if not task_type:
            task_type = "General"
        task_name = cell(cells, ci_name) if ci_name >= 0 else cell(cells, 2)
        if not task_name:
            task_name = "-"
        due_str = cell(cells, ci_due) if ci_due >= 0 else cell(cells, 3)
        due_date = None
        if due_str:
            try:
                from datetime import datetime
                dt = datetime.strptime(due_str[:10], "%Y-%m-%d")
                due_date = dt.isoformat()
            except Exception:
                try:
                    dt = datetime.strptime(due_str[:10], "%d/%m/%Y")
                    due_date = dt.isoformat()
                except Exception:
                    pass
        tasks.append({
            "client_name": client or "Unknown",
            "task_type": task_type or "General",
            "task_name": task_name or "-",
            "due_date": due_date,
        })
    return [t for t in tasks if t.get("client_name") and t["client_name"] != "Unknown"]


def _extract_tasks_from_text(text: str) -> List[dict]:
    """Try CSV-style or tab-separated lines from body."""
    if not text or not text.strip():
        return []
    rows = _parse_csv_text(text)
    if not rows:
        lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
        rows = [ln.split("\t") if "\t" in ln else ln.split(",") for ln in lines]
        rows = [[c.strip() for c in r] for r in rows]
    return _rows_to_tasks(rows)


def _extract_tasks_from_attachment(payload: bytes, filename: str) -> List[dict]:
    """Parse CSV attachment."""
    if not filename.lower().endswith(".csv"):
        return []
    try:
        text = payload.decode("utf-8", errors="replace")
        rows = _parse_csv_text(text)
        return _rows_to_tasks(rows)
    except Exception:
        return []


def fetch_and_parse_emails(
    max_emails: int = 50,
    since_days: Optional[int] = None,
) -> List[dict]:
    """
    Connect to IMAP, fetch recent emails, parse body/attachments into task rows.
    Returns list of task dicts (client_name, task_type, task_name, due_date).
    """
    if not settings.imap_host or not settings.imap_user or not settings.imap_password:
        return []

    all_tasks: List[dict] = []
    seen: set = set()

    try:
        if settings.imap_use_ssl:
            M = imaplib.IMAP4_SSL(settings.imap_host)
        else:
            M = imaplib.IMAP4(settings.imap_host)
        M.login(settings.imap_user, settings.imap_password)
        M.select(settings.imap_folder, readonly=True)

        # Search: recent or since date
        if since_days is not None:
            from datetime import datetime, timedelta
            since = (datetime.utcnow() - timedelta(days=since_days)).strftime("%d-%b-%Y")
            _, nums = M.search(None, f"(SINCE {since})")
        else:
            _, nums = M.search(None, "ALL")
        id_list = nums[0].split()
        if not id_list:
            M.close()
            M.logout()
            return []
        to_fetch = id_list[-max_emails:] if len(id_list) > max_emails else id_list

        for num in reversed(to_fetch):
            _, data = M.fetch(num, "(RFC822)")
            if not data or not data[0]:
                continue
            raw = data[0][1]
            msg = email.message_from_bytes(raw, policy=policy.default)
            body_text = ""
            for part in msg.walk():
                if part.get_content_maintype() == "multipart":
                    continue
                if part.get_content_type() == "text/plain":
                    try:
                        body_text = part.get_content() or ""
                        break
                    except Exception:
                        pass
            if not body_text and msg.get_body(preferencelist=("plain",)):
                try:
                    body_text = msg.get_body(preferencelist=("plain",)).get_content() or ""
                except Exception:
                    pass

            # Prefer CSV attachment over body
            for part in msg.walk():
                fn = part.get_filename()
                if fn and fn.lower().endswith(".csv"):
                    payload = part.get_payload(decode=True)
                    if payload:
                        tasks = _extract_tasks_from_attachment(payload, fn)
                        for t in tasks:
                            key = (t.get("client_name"), t.get("task_type"), t.get("task_name"))
                            if key not in seen:
                                seen.add(key)
                                all_tasks.append(t)
                    break
            else:
                if body_text:
                    tasks = _extract_tasks_from_text(body_text)
                    for t in tasks:
                        key = (t.get("client_name"), t.get("task_type"), t.get("task_name"))
                        if key not in seen:
                            seen.add(key)
                            all_tasks.append(t)

        M.close()
        M.logout()
    except Exception as e:
        raise RuntimeError(f"IMAP fetch failed: {e}") from e

    return all_tasks
