"""Intent (transaction creation) API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.preconfirm.service import create_intent, get_intent, list_intents

router = APIRouter(prefix="/api/intents", tags=["intents"])


class CreateIntentRequest(BaseModel):
    recipient_address: str
    amount_sats: int = Field(ge=546)  # Dust limit
    fee_rate_sat_vb: int | None = Field(default=None, ge=1, le=1000)


@router.post("")
def create_intent_endpoint(req: CreateIntentRequest, db: Session = Depends(get_db)):
    """Create a transaction intent (funded + signed raw tx, not broadcast)."""
    try:
        result = create_intent(
            db=db,
            recipient_address=req.recipient_address,
            amount_sats=req.amount_sats,
            fee_rate_sat_vb=req.fee_rate_sat_vb,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail={"code": "INTENT_ERROR", "message": str(e)})
    except Exception as e:
        raise HTTPException(status_code=500, detail={"code": "INTERNAL_ERROR", "message": str(e)})


@router.get("")
def list_intents_endpoint(db: Session = Depends(get_db)):
    """List all intents."""
    return list_intents(db)


@router.get("/{intent_id}")
def get_intent_endpoint(intent_id: str, db: Session = Depends(get_db)):
    """Get a specific intent by ID."""
    result = get_intent(db, intent_id)
    if not result:
        raise HTTPException(
            status_code=404, detail={"code": "NOT_FOUND", "message": f"Intent {intent_id} not found"}
        )
    return result
