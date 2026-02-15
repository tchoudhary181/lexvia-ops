from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.analyst import Analyst
from app.schemas.analyst import AnalystCreate, AnalystResponse

router = APIRouter(prefix="/analysts", tags=["analysts"])


@router.get("", response_model=List[AnalystResponse])
def list_analysts(db: Session = Depends(get_db)):
    return db.query(Analyst).order_by(Analyst.id).all()


@router.post("", response_model=AnalystResponse)
def create_analyst(payload: AnalystCreate, db: Session = Depends(get_db)):
    # DB may have NOT NULL on name; use initials when name is missing
    name = (payload.name or "").strip() or (payload.initials or "").strip() or ""
    a = Analyst(name=name, initials=payload.initials)
    db.add(a)
    db.commit()
    db.refresh(a)
    return a
