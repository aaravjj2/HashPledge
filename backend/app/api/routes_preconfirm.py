"""Preconfirmation (receipt issuance) API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.preconfirm.service import (
    InsufficientBondError,
    get_receipt,
    get_receipt_conflicts,
    issue_preconfirmation,
    list_receipts,
    refresh_receipt,
)

router = APIRouter(prefix="/api", tags=["preconfirmations"])


class PreconfirmRequest(BaseModel):
    intent_id: str
    valid_for_blocks: int = Field(default=2, ge=1, le=100)
    miner_id: str = "miner-1"
    auto_broadcast: bool = True
    simulate_noncompliance: bool = False


@router.post("/preconfirm")
def preconfirm_endpoint(req: PreconfirmRequest, db: Session = Depends(get_db)):
    """Issue a preconfirmation receipt for an intent."""
    try:
        result = issue_preconfirmation(
            db=db,
            intent_id=req.intent_id,
            valid_for_blocks=req.valid_for_blocks,
            miner_id=req.miner_id,
            auto_broadcast=req.auto_broadcast,
            simulate_noncompliance=req.simulate_noncompliance,
        )
        return result
    except InsufficientBondError as e:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "INSUFFICIENT_BOND",
                "message": str(e),
                "available": e.available,
                "required": e.required,
                "miner_id": e.miner_id,
            }
        )
    except ValueError as e:
        raise HTTPException(
            status_code=400, detail={"code": "PRECONFIRM_ERROR", "message": str(e)}
        )
    except Exception as e:
        raise HTTPException(
            status_code=500, detail={"code": "INTERNAL_ERROR", "message": str(e)}
        )


@router.get("/receipts")
def list_receipts_endpoint(db: Session = Depends(get_db)):
    """List all receipts."""
    return list_receipts(db)


@router.get("/receipts/{receipt_id}")
def get_receipt_endpoint(receipt_id: str, db: Session = Depends(get_db)):
    """Get a specific receipt by ID."""
    result = get_receipt(db, receipt_id)
    if not result:
        raise HTTPException(
            status_code=404,
            detail={"code": "NOT_FOUND", "message": f"Receipt {receipt_id} not found"},
        )
    return result


@router.post("/receipts/{receipt_id}/refresh")
def refresh_receipt_endpoint(receipt_id: str, db: Session = Depends(get_db)):
    """Re-check inclusion status of a receipt against the chain."""
    try:
        return refresh_receipt(db, receipt_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": str(e)})
    except Exception as e:
        raise HTTPException(
            status_code=500, detail={"code": "INTERNAL_ERROR", "message": str(e)}
        )


@router.get("/receipts/{receipt_id}/conflicts")
def get_receipt_conflicts_endpoint(receipt_id: str, db: Session = Depends(get_db)):
    """Get conflicts for a receipt (equivocation detection)."""
    try:
        return get_receipt_conflicts(db, receipt_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": str(e)})
    except Exception as e:
        raise HTTPException(
            status_code=500, detail={"code": "INTERNAL_ERROR", "message": str(e)}
        )
