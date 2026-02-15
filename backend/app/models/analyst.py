from sqlalchemy import Column, Integer, String, DateTime
from app.database import Base
from datetime import datetime


class Analyst(Base):
    __tablename__ = "analysts"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=True, index=True)
    initials = Column(String(20), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
