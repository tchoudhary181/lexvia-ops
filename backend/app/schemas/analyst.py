from pydantic import BaseModel
from typing import Optional


class AnalystCreate(BaseModel):
    name: Optional[str] = None
    initials: Optional[str] = None


class AnalystResponse(BaseModel):
    id: int
    name: Optional[str] = None
    initials: Optional[str] = None

    class Config:
        from_attributes = True
