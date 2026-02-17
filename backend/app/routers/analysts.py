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
    a = Analyst(
        initials=(payload.initials or "").strip() or None,
        full_name=(payload.full_name or "").strip() or None,
        team=(payload.team or "").strip() or None,
    )
    db.add(a)
    db.commit()
    db.refresh(a)
    return a
