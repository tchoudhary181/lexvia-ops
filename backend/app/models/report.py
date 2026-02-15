from sqlalchemy import Column, Integer, String, DateTime
from app.database import Base
from datetime import datetime


class ReportRun(Base):
    __tablename__ = "report_runs"

    id = Column(Integer, primary_key=True, index=True)
    report_type = Column(String(50), nullable=False)
    params = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
