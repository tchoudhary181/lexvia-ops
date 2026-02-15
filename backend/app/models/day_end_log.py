"""
Day-end productivity log: billable + non-billable activity per analyst per day.
Module 4 — Day-End Productivity Logger.
"""
from datetime import date, datetime
from sqlalchemy import Column, Integer, String, Date, DateTime, ForeignKey, Text
from app.database import Base


class DayEndLog(Base):
    """Daily analyst log: work categorization (billable / non-billable)."""
    __tablename__ = "day_end_logs"

    id = Column(Integer, primary_key=True, index=True)
    analyst_id = Column(Integer, ForeignKey("analysts.id"), nullable=False, index=True)
    log_date = Column(Date, nullable=False, index=True)
    category = Column(String(64), nullable=False, index=True)  # e.g. "billable", "non_billable", "training"
    description = Column(Text, nullable=True)
    minutes = Column(Integer, nullable=False, default=0)
    task_count = Column(Integer, nullable=True)  # optional link to task volume
    created_at = Column(DateTime, default=datetime.utcnow)
