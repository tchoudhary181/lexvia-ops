"""
Cron/email task intake: run email parser and bulk-insert into task DB.
Trigger via: POST /api/v1/intake/run-email (e.g. from cron or scheduler).
"""
from typing import Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.task import Task, TaskSource
from app.services.email_parser import fetch_and_parse_emails

router = APIRouter(prefix="/intake", tags=["intake"])


@router.post("/run-email")
def run_email_intake(
    max_emails: int = 50,
    since_days: Optional[int] = None,
    db: Session = Depends(get_db),
):
    """
    Fetch recent emails via IMAP, parse to tasks, insert into task DB.
    Requires IMAP_HOST, IMAP_USER, IMAP_PASSWORD in env.
    Call from cron: curl -X POST 'http://localhost:8000/api/v1/intake/run-email'
    """
    if not settings.imap_host or not settings.imap_user or not settings.imap_password:
        return {
            "ok": False,
            "error": "Email intake not configured. Set IMAP_HOST, IMAP_USER, IMAP_PASSWORD in .env",
            "created": 0,
        }
    try:
        tasks = fetch_and_parse_emails(max_emails=max_emails, since_days=since_days)
    except Exception as e:
        return {"ok": False, "error": str(e), "created": 0}

    created = 0
    for t in tasks:
        task = Task(
            client_name=t["client_name"],
            task_type=t["task_type"],
            task_name=t["task_name"],
            source=TaskSource.EMAIL,
            due_date=t.get("due_date"),
        )
        db.add(task)
        created += 1
    if created:
        db.commit()
    return {"ok": True, "created": created, "parsed": len(tasks)}
