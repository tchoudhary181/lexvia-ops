import enum
from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Date, ForeignKey, Enum, Text
from app.database import Base


class TaskSource(str, enum.Enum):
    CLOUDLEX = "Cloudlex"
    EMAIL = "Email"
    MANUAL = "Manual"
    CRON = "Cron"
    CSV = "CSV"


class TaskStatus(str, enum.Enum):
    PENDING = "Pending"
    ASSIGNED = "Assigned"
    WIP = "In Progress"
    DELIVERED = "Delivered"
    NON_WORKABLE = "Non-Workable"
    REASSIGNED = "Reassigned"
    NOT_DELIVERED = "Not Delivered"


class Task(Base):
    """
    Pipeline task: Client, Source, Case Name, Assignment Receiving date, Assigned to,
    Due date, Date Delivered to client, Status, Reason (if pending), Comments,
    Task assigned by (Attorney Name/Email), Lead Attorney, Attorney, Paralegal, Clarification dates.
    """
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    # Client, Source, Case Name
    client_id = Column(Integer, ForeignKey("clients.id"), nullable=True, index=True)
    client_name = Column(String(255), nullable=False, index=True)
    source = Column(Enum(TaskSource), default=TaskSource.MANUAL, nullable=False)
    matter_name = Column(String(255), nullable=True, index=True)  # Case Name
    task_type = Column(String(255), nullable=False, index=True)
    task_name = Column(String(255), nullable=False, index=True)
    # Assignment Receiving date, Assigned to, Due date, Date Delivered to client
    date_received = Column(Date, nullable=True, index=True)  # Assignment Receiving date
    assigned_to_id = Column(Integer, ForeignKey("analysts.id"), nullable=True, index=True)
    due_date = Column(DateTime, nullable=True)
    delivery_date = Column(DateTime, nullable=True)  # Date Delivered to client
    status = Column(Enum(TaskStatus), default=TaskStatus.PENDING, nullable=False)
    reason_if_pending = Column(Text, nullable=True)  # Reason, if pending
    comments = Column(Text, nullable=True)
    # Task assigned by - Attorney Name/Email, Lead Attorney, Attorney, Paralegal
    task_assigned_by = Column(String(500), nullable=True)  # Attorney Name/Email
    lead_attorney = Column(String(255), nullable=True, index=True)
    attorney = Column(String(255), nullable=True, index=True)
    paralegal = Column(String(255), nullable=True, index=True)
    clarification_dates = Column(String(500), nullable=True)  # e.g. comma-separated or single date
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
