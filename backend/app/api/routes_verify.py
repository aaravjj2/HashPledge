"""Receipt verification API routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.preconfirm.service import verify_receipt

router = APIRouter(prefix="/api/verify", tags=["verification"])


@router.get("/receipt/{receipt_id}")
def verify_receipt_endpoint(receipt_id: str, db: Session = Depends(get_db)):
    """Verify a preconfirmation receipt: signature + chain inclusion + expiry."""
    try:
        return verify_receipt(db, receipt_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": str(e)})
    except Exception as e:
        raise HTTPException(
            status_code=500, detail={"code": "VERIFICATION_ERROR", "message": str(e)}
        )
