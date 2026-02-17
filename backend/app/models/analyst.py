from sqlalchemy import Column, Integer, String, DateTime
from app.database import Base
from datetime import datetime


class Analyst(Base):
    """Analyst. PK is id only; initials are not unique and must not be used as key."""
    __tablename__ = "analysts"

    id = Column(Integer, primary_key=True, index=True)
    initials = Column(String(20), nullable=True, index=True)
    full_name = Column(String(255), nullable=True, index=True)
    team = Column(String(64), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
