"""
Status change audit log for pipeline. Tracks who changed what and when.
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from app.database import Base


class StatusLog(Base):
    """Audit log: task status changes (from_status, to_status, changed_at, changed_by)."""
    __tablename__ = "status_logs"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False, index=True)
    from_status = Column(String(64), nullable=True)
    to_status = Column(String(64), nullable=False)
    changed_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    changed_by_id = Column(Integer, ForeignKey("analysts.id"), nullable=True)
    comment = Column(Text, nullable=True)
