"""
GET /api/vision — текст Vision & Mission (одна стрічка в базі).
PUT /api/vision — зберегти текст. Агент читає його з бази як контекст для порад.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from models.database import VisionMission, get_db
from models.schemas import VisionUpdate

router = APIRouter(prefix="/api/vision", tags=["vision"])


@router.get("")
def get_vision(db: Session = Depends(get_db)):
    row = db.query(VisionMission).first()
    return {"content": row.content if row else ""}


@router.put("")
def save_vision(payload: VisionUpdate, db: Session = Depends(get_db)):
    content = payload.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="Vision is empty")
    row = db.query(VisionMission).first()
    if row:
        row.content = content
    else:
        db.add(VisionMission(content=content))
    db.commit()
    return {"ok": True, "content": content}
