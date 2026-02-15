from datetime import date
from sqlalchemy import Column, Integer, String, Date, ForeignKey
from app.database import Base


class ProductionEntry(Base):
    __tablename__ = "production_entries"

    id = Column(Integer, primary_key=True, index=True)
    entry_date = Column(Date, nullable=False, index=True)
    client_name = Column(String(255), nullable=False, index=True)
    task_type = Column(String(255), nullable=False, index=True)
    analyst_id = Column(Integer, ForeignKey("analysts.id"), nullable=False, index=True)
    volume = Column(Integer, nullable=False, default=0)
