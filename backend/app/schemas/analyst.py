from pydantic import BaseModel
from typing import Optional


class AnalystCreate(BaseModel):
    initials: Optional[str] = None
    full_name: Optional[str] = None
    team: Optional[str] = None


class AnalystResponse(BaseModel):
    id: int
    initials: Optional[str] = None
    full_name: Optional[str] = None
    team: Optional[str] = None

    class Config:
        from_attributes = True
