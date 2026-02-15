from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.apt import APTConfig
from app.schemas.apt import APTCreate, APTResponse

router = APIRouter(prefix="/apt", tags=["apt"])


@router.get("", response_model=List[APTResponse])
def list_apt(db: Session = Depends(get_db)):
    return db.query(APTConfig).order_by(APTConfig.task_type).all()


@router.post("", response_model=APTResponse)
def create_or_update_apt(payload: APTCreate, db: Session = Depends(get_db)):
    existing = db.query(APTConfig).filter(APTConfig.task_type == payload.task_type).first()
    if existing:
        existing.minutes = payload.minutes
        db.commit()
        db.refresh(existing)
        return existing
    apt = APTConfig(task_type=payload.task_type, minutes=payload.minutes)
    db.add(apt)
    db.commit()
    db.refresh(apt)
    return apt


@router.delete("/{apt_id}")
def delete_apt(apt_id: int, db: Session = Depends(get_db)):
    apt = db.query(APTConfig).filter(APTConfig.id == apt_id).first()
    if not apt:
        raise HTTPException(status_code=404, detail="APT entry not found")
    db.delete(apt)
    db.commit()
    return {"ok": True, "deleted_id": apt_id}


@router.delete("")
def delete_all_apt(db: Session = Depends(get_db)):
    deleted = db.query(APTConfig).delete()
    db.commit()
    return {"ok": True, "deleted_count": deleted}
