from sqlalchemy import Column, Integer, String, DateTime
from app.database import Base
from datetime import datetime


class APTConfig(Base):
    """APT mapping: task_type -> minutes. PK id; UNIQUE(task_type)."""
    __tablename__ = "apt_config"

    id = Column(Integer, primary_key=True, index=True)
    task_type = Column(String(255), unique=True, nullable=False, index=True)
    minutes = Column(Integer, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
