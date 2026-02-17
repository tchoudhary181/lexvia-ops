from sqlalchemy import Column, Integer, String, DateTime
from app.database import Base
from datetime import datetime


class Client(Base):
    """Client/firm. PK is id only; never use name as key."""
    __tablename__ = "clients"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), unique=True, nullable=False, index=True)
    firm_code = Column(String(64), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
