from pydantic import BaseModel


class APTCreate(BaseModel):
    task_type: str
    minutes: int


class APTResponse(BaseModel):
    id: int
    task_type: str
    minutes: int

    class Config:
        from_attributes = True
