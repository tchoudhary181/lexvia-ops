from datetime import date
from sqlalchemy import Column, Integer, String, Date, ForeignKey, JSON
from app.database import Base


class ProductionEntry(Base):
    """One row from a monthly production report. Core fields + extra_data = all report columns except comment."""
    __tablename__ = "production_entries"

    id = Column(Integer, primary_key=True, index=True)
    entry_date = Column(Date, nullable=False, index=True)
    client_name = Column(String(255), nullable=False, index=True)
    task_type = Column(String(255), nullable=False, index=True)
    analyst_id = Column(Integer, ForeignKey("analysts.id"), nullable=True, index=True)
    volume = Column(Integer, nullable=False, default=0)
    # All other columns from the report (excluding comment column). Keys = column names, values = serializable.
    extra_data = Column(JSON, nullable=True)
