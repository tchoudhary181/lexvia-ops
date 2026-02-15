from datetime import date
from pydantic import BaseModel


class ProductionEntryCreate(BaseModel):
    entry_date: date
    client_name: str
    task_type: str
    analyst_id: int
    volume: int


class ProductionEntryResponse(BaseModel):
    id: int
    entry_date: date
    client_name: str
    task_type: str
    analyst_id: int
    volume: int

    class Config:
        from_attributes = True
