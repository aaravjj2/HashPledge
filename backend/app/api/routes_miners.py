"""Miner metadata and reputation API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.preconfirm.service import get_miners, topup_miner_capacity

router = APIRouter(prefix="/api/miners", tags=["miners"])


@router.get("")
def list_miners(db: Session = Depends(get_db)):
    """List all miners with their bond balances and reputation."""
    return get_miners(db)


# MILESTONE 3: Bond capacity topup (DEMO only)

class TopupRequest(BaseModel):
    amount_sats: int = Field(gt=0, le=1_000_000)


@router.post("/{miner_id}/topup")
def topup_miner(miner_id: str, req: TopupRequest, db: Session = Depends(get_db)):
    """
    Top up miner bond capacity (DEMO only, feature-flagged).
    
    This endpoint is for demonstration purposes only and is disabled in production.
    """
    try:
        return topup_miner_capacity(db, miner_id, req.amount_sats)
    except ValueError as e:
        raise HTTPException(
            status_code=400 if "disabled" in str(e).lower() else 404,
            detail={"code": "TOPUP_ERROR", "message": str(e)}
        )
    except Exception as e:
        raise HTTPException(
            status_code=500, detail={"code": "INTERNAL_ERROR", "message": str(e)}
        )
