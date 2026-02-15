"""
Execution log: task completion by analyst with timestamp and billable flag.
Created when analyst marks task Delivered. Single source for monthly production & billing.
"""
from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Boolean, ForeignKey
from app.database import Base


class ExecutionLog(Base):
    """Log of task completion: task_id, analyst_id, completed_at, billable_flag."""
    __tablename__ = "execution_logs"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(Integer, ForeignKey("tasks.id"), nullable=False, index=True)
    analyst_id = Column(Integer, ForeignKey("analysts.id"), nullable=False, index=True)
    analyst_name = Column(String(255), nullable=True)  # denormalized for reporting
    completed_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    billable_flag = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
