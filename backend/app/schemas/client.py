from pydantic import BaseModel
from typing import Optional


class ClientCreate(BaseModel):
    name: str
    firm_code: Optional[str] = None


class ClientResponse(BaseModel):
    id: int
    name: str
    firm_code: Optional[str] = None

    class Config:
        from_attributes = True
