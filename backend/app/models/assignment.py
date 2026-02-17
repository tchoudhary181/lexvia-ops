"""
Assignment record: audit trail of task assignments.
Module 2 — Pipeline Manager.
"""
from datetime import datetime
from sqlalchemy import Column, Integer, DateTime, ForeignKey
from app.database import Base


class Assignment(Base):
    """History of task assignments. PK is id only."""
    __tablename__ = "assignments"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False, index=True)
    analyst_id = Column(Integer, ForeignKey("analysts.id"), nullable=False, index=True)
    assigned_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    due_date = Column(DateTime, nullable=True)
