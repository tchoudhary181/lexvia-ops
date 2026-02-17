"""Monthly production aggregate. PK id; UNIQUE(month, client_id, task_type, analyst_id)."""
from datetime import date
from sqlalchemy import Column, Integer, String, Date, ForeignKey, UniqueConstraint
from app.database import Base


class MonthlyProduction(Base):
    __tablename__ = "monthly_production"

    __table_args__ = (
        UniqueConstraint("month", "client_id", "task_type", "analyst_id", name="uq_monthly_production"),
    )

    id = Column(Integer, primary_key=True, index=True)
    month = Column(Date, nullable=False, index=True)
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=False, index=True)
    task_type = Column(String(255), nullable=False, index=True)
    analyst_id = Column(Integer, ForeignKey("analysts.id"), nullable=False, index=True)
    total_count = Column(Integer, nullable=False, default=0)
