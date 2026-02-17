from datetime import datetime, date
from pydantic import BaseModel
from typing import Optional


class TaskCreate(BaseModel):
    client_name: str
    task_type: str
    task_name: str
    source: str = "Manual"
    matter_name: Optional[str] = None  # Case Name
    date_received: Optional[date] = None  # Assignment Receiving date
    due_date: Optional[datetime] = None
    task_assigned_by: Optional[str] = None  # Attorney Name/Email
    lead_attorney: Optional[str] = None
    attorney: Optional[str] = None
    paralegal: Optional[str] = None
    clarification_dates: Optional[str] = None


class TaskUpdate(BaseModel):
    assigned_to_id: Optional[int] = None
    status: Optional[str] = None
    source: Optional[str] = None
    delivery_date: Optional[datetime] = None
    due_date: Optional[datetime] = None
    comments: Optional[str] = None
    reason_if_pending: Optional[str] = None
    task_assigned_by: Optional[str] = None
    lead_attorney: Optional[str] = None
    attorney: Optional[str] = None
    paralegal: Optional[str] = None
    clarification_dates: Optional[str] = None


class TaskResponse(BaseModel):
    id: int
    client_name: str
    source: str
    matter_name: Optional[str] = None  # Case Name
    task_type: str
    task_name: str
    date_received: Optional[date] = None  # Assignment Receiving date
    assigned_to_id: Optional[int] = None  # Assigned to
    due_date: Optional[datetime] = None
    delivery_date: Optional[datetime] = None  # Date Delivered to client
    status: str
    reason_if_pending: Optional[str] = None
    comments: Optional[str] = None
    task_assigned_by: Optional[str] = None  # Attorney Name/Email
    lead_attorney: Optional[str] = None
    attorney: Optional[str] = None
    paralegal: Optional[str] = None
    clarification_dates: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True
