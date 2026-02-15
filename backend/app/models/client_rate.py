"""
Billing: rate per task by client (and optionally task_type). Used for billing summary.
"""
from datetime import datetime
from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey
from app.database import Base


class ClientRate(Base):
    """Rate per task for a client. Optional task_type = default rate for all task types."""
    __tablename__ = "client_rates"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    task_type = Column(String(255), nullable=True, index=True)  # null = default for client
    rate_per_task = Column(Float, nullable=False)
    currency = Column(String(8), nullable=False, default="USD")
    created_at = Column(DateTime, default=datetime.utcnow)
