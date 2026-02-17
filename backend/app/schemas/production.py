from datetime import date
from typing import Any, Optional
from pydantic import BaseModel


class ProductionEntryCreate(BaseModel):
    entry_date: date
    client_name: str
    task_type: str
    analyst_id: int
    volume: int
    extra_data: Optional[dict[str, Any]] = None


class ProductionEntryResponse(BaseModel):
    id: int
    entry_date: date
    client_name: str
    task_type: str
    analyst_id: Optional[int] = None
    volume: int
    extra_data: Optional[dict[str, Any]] = None

    class Config:
        from_attributes = True
