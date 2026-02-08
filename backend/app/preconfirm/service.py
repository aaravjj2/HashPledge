"""Preconfirmation service — issue, refresh, verify receipts and manage miner bonds."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.bitcoin.rpc import BitcoinRPCError, get_rpc
from app.bitcoin.wallet import get_wallet
from app.core.clock import now_unix
from app.core.config import get_settings
from app.core.logging import get_logger
from app.db.models import (
    Intent,
    IntentStatus,
    LedgerEvent,
    MinerLedger,
    Receipt,
    ReceiptStatus,
)
from app.preconfirm.crypto import get_key_manager, sign_commitment, verify_signature
from app.preconfirm.encoding import CommitmentFields, compute_policy_flags
from app.preconfirm.utxo import compute_utxo_fingerprint, check_fingerprint_overlap

logger = get_logger("preconfirm.service")


class InsufficientBondError(Exception):
    """Raised when miner has insufficient bond capacity."""
    def __init__(self, available: int, required: int, miner_id: str):
        self.available = available
        self.required = required
        self.miner_id = miner_id
        super().__init__(f"Insufficient bond for {miner_id}: available={available}, required={required}")


# ---------- Intent operations ----------


def create_intent(
    db: Session,
    recipient_address: str,
    amount_sats: int,
    fee_rate_sat_vb: int | None = None,
) -> dict:
    """Create a transaction intent (funded + signed raw tx, not broadcast)."""
    settings = get_settings()
    fee_rate = fee_rate_sat_vb or settings.default_fee_rate_sat_vb
    wallet = get_wallet()
    rpc = get_rpc()

    # Get chain tip
    height = rpc.getblockcount()
    bestblockhash = rpc.getbestblockhash()

    # Create funded/signed tx
    tx_hex, txid = wallet.create_funded_signed_tx(recipient_address, amount_sats, fee_rate)

    intent = Intent(
        id=str(uuid.uuid4()),
        recipient_address=recipient_address,
        amount_sats=amount_sats,
        fee_rate_sat_vb=fee_rate,
        tx_hex=tx_hex,
        txid=txid,
        created_height=height,
        anchor_bestblockhash=bestblockhash,
        status=IntentStatus.CREATED,
    )
    db.add(intent)
    db.commit()
    db.refresh(intent)

    logger.info(f"Intent created: id={intent.id}, txid={txid}, amount={amount_sats} sats")

    return {
        "intent_id": intent.id,
        "tx_hex": intent.tx_hex,
        "txid": intent.txid,
        "created_height": intent.created_height,
        "anchor_bestblockhash": intent.anchor_bestblockhash,
        "recipient_address": intent.recipient_address,
        "amount_sats": intent.amount_sats,
        "fee_rate_sat_vb": intent.fee_rate_sat_vb,
        "status": intent.status.value,
    }


def get_intent(db: Session, intent_id: str) -> dict | None:
    intent = db.query(Intent).filter(Intent.id == intent_id).first()
    if not intent:
        return None
    return _intent_to_dict(intent)


def list_intents(db: Session) -> list[dict]:
    intents = db.query(Intent).order_by(Intent.created_at.desc()).all()
    return [_intent_to_dict(i) for i in intents]


def _intent_to_dict(intent: Intent) -> dict:
    return {
        "intent_id": intent.id,
        "tx_hex": intent.tx_hex,
        "txid": intent.txid,
        "created_height": intent.created_height,
        "anchor_bestblockhash": intent.anchor_bestblockhash,
        "recipient_address": intent.recipient_address,
        "amount_sats": intent.amount_sats,
        "fee_rate_sat_vb": intent.fee_rate_sat_vb,
        "status": intent.status.value,
        "created_at": intent.created_at.isoformat() if intent.created_at else None,
    }


# ---------- Preconfirmation operations ----------


def issue_preconfirmation(
    db: Session,
    intent_id: str,
    valid_for_blocks: int = 2,
    miner_id: str = "miner-1",
    auto_broadcast: bool = True,
    simulate_noncompliance: bool = False,
) -> dict:
    """Issue a preconfirmation receipt for an intent."""
    settings = get_settings()
    rpc = get_rpc()
    wallet = get_wallet()
    key_mgr = get_key_manager()

    # Fetch intent
    intent = db.query(Intent).filter(Intent.id == intent_id).first()
    if not intent:
        raise ValueError(f"Intent not found: {intent_id}")

    # Compute UTXO fingerprint for equivocation detection
    try:
        utxo_fingerprint = compute_utxo_fingerprint(intent.tx_hex)
    except Exception as e:
        logger.error(f"Failed to compute UTXO fingerprint: {e}")
        utxo_fingerprint = None

    # Check for conflicts (equivocation detection)
    conflicts = []
    if utxo_fingerprint:
        # Find all active receipts from this miner
        active_receipts = db.query(Receipt).filter(
            Receipt.miner_id == miner_id,
            Receipt.status.in_([ReceiptStatus.ISSUED, ReceiptStatus.BROADCAST]),
        ).all()
        
        for existing_receipt in active_receipts:
            if existing_receipt.utxo_fingerprint:
                # Check if fingerprints overlap (shared inputs = equivocation)
                existing_intent = db.query(Intent).filter(
                    Intent.id == existing_receipt.intent_id
                ).first()
                if existing_intent and check_fingerprint_overlap(
                    utxo_fingerprint, intent.tx_hex,
                    existing_receipt.utxo_fingerprint, existing_intent.tx_hex
                ):
                    conflicts.append(existing_receipt.id)
                    logger.warning(
                        f"Equivocation detected: new intent {intent_id} conflicts with receipt {existing_receipt.id}"
                    )

    # Get chain tip
    height = rpc.getblockcount()
    bestblockhash = rpc.getbestblockhash()

    # Ensure miner exists in ledger
    _ensure_miner(db, miner_id)

    # Get miner key
    privkey, _ = key_mgr.get_or_create_key(miner_id)
    pubkey_hex = key_mgr.get_pubkey_hex(miner_id)

    # Compute policy flags
    policy_flags = compute_policy_flags(auto_broadcast, simulate_noncompliance)

    # Build commitment
    issued_at = now_unix()
    fields = CommitmentFields(
        miner_id=miner_id,
        miner_pubkey_hex=pubkey_hex,
        chain_anchor_bestblockhash=bestblockhash,
        chain_anchor_height=height,
        txid=intent.txid,
        valid_from_height=height,
        valid_until_height=height + valid_for_blocks,
        issued_at_unix=issued_at,
        policy_flags=policy_flags,
    )

    # Sign
    message_bytes = fields.to_message_bytes()
    commitment_hash = fields.commitment_hash()
    signature = sign_commitment(privkey, message_bytes)

    # Determine initial status
    if conflicts:
        # Equivocation detected - mark as EQUIVOCATED
        status = ReceiptStatus.EQUIVOCATED
        status_reason = f"Equivocation: conflicts with {len(conflicts)} existing receipt(s)"
        logger.warning(f"Marking receipt as EQUIVOCATED due to conflicts with {conflicts}")
    else:
        status = ReceiptStatus.ISSUED
        status_reason = None

    # Broadcast if requested and not simulating noncompliance and no conflicts
    if auto_broadcast and not simulate_noncompliance and not conflicts:
        try:
            wallet.broadcast_tx(intent.tx_hex)
            status = ReceiptStatus.BROADCAST
            intent.status = IntentStatus.BROADCAST
            db.commit()
            logger.info(f"Transaction broadcast: txid={intent.txid}")
        except BitcoinRPCError as e:
            if "already in block chain" in e.message or "already known" in e.message:
                status = ReceiptStatus.BROADCAST
                logger.info(f"Transaction already broadcast: txid={intent.txid}")
            else:
                raise

    # Reserve bond
    bond_amount = settings.bond_per_preconfirm
    _reserve_bond(db, miner_id, bond_amount)

    # Create receipt
    receipt = Receipt(
        id=str(uuid.uuid4()),
        intent_id=intent_id,
        miner_id=miner_id,
        miner_pubkey_hex=pubkey_hex,
        txid=intent.txid,
        commitment_hash=commitment_hash,
        signature=signature,
        chain_anchor_bestblockhash=bestblockhash,
        chain_anchor_height=height,
        anchor_bestblockhash=bestblockhash,  # Store for reorg detection
        anchor_height=height,
        valid_from_height=height,
        valid_until_height=height + valid_for_blocks,
        issued_at_unix=issued_at,
        policy_flags=policy_flags,
        status=status,
        utxo_fingerprint=utxo_fingerprint,
        status_reason=status_reason,
        conflict_receipt_ids=json.dumps(conflicts) if conflicts else None,
        bond_reserved=bond_amount,
    )
    db.add(receipt)

    # If equivocation detected, mark conflicting receipts as EQUIVOCATED too
    if conflicts:
        for conflict_id in conflicts:
            conflict_receipt = db.query(Receipt).filter(Receipt.id == conflict_id).first()
            if conflict_receipt and conflict_receipt.status in [ReceiptStatus.ISSUED, ReceiptStatus.BROADCAST]:
                conflict_receipt.status = ReceiptStatus.EQUIVOCATED
                conflict_receipt.status_reason = f"Equivocation: conflicts with receipt {receipt.id}"
                # Add this receipt to the conflict's conflict list
                existing_conflicts = json.loads(conflict_receipt.conflict_receipt_ids or "[]")
                if receipt.id not in existing_conflicts:
                    existing_conflicts.append(receipt.id)
                conflict_receipt.conflict_receipt_ids = json.dumps(existing_conflicts)
                logger.info(f"Marked receipt {conflict_id} as EQUIVOCATED due to conflict")

    # Record ledger event
    ledger = db.query(MinerLedger).filter(MinerLedger.miner_id == miner_id).first()
    event = LedgerEvent(
        miner_id=miner_id,
        receipt_id=receipt.id,
        event_type="RESERVE",
        amount=bond_amount,
        balance_after=ledger.total_bond - ledger.reserved_bond if ledger else 0,
        reason=f"Bond reserved for receipt {receipt.id}",
    )
    db.add(event)

    # Handle equivocation slashing
    if conflicts:
        _slash_for_equivocation(db, receipt, ledger)
        # Also slash conflicting receipts
        for conflict_id in conflicts:
            conflict_receipt = db.query(Receipt).filter(Receipt.id == conflict_id).first()
            if conflict_receipt:
                _slash_for_equivocation(db, conflict_receipt, ledger)

    # Update miner stats
    if ledger:
        ledger.receipts_issued += 1
        if conflicts:
            ledger.receipts_equivocated += 1

    db.commit()
    db.refresh(receipt)

    logger.info(
        f"Receipt issued: id={receipt.id}, txid={intent.txid}, "
        f"valid_until={receipt.valid_until_height}, status={status.value}"
    )

    return _receipt_to_dict(receipt, fields)


def get_receipt(db: Session, receipt_id: str) -> dict | None:
    receipt = db.query(Receipt).filter(Receipt.id == receipt_id).first()
    if not receipt:
        return None
    fields = _reconstruct_fields(receipt)
    return _receipt_to_dict(receipt, fields)


def get_receipt_conflicts(db: Session, receipt_id: str) -> dict:
    """Get conflicts for a receipt (equivocation detection)."""
    receipt = db.query(Receipt).filter(Receipt.id == receipt_id).first()
    if not receipt:
        raise ValueError(f"Receipt not found: {receipt_id}")
    
    conflict_ids = json.loads(receipt.conflict_receipt_ids) if receipt.conflict_receipt_ids else []
    conflicts = []
    
    for conflict_id in conflict_ids:
        conflict_receipt = db.query(Receipt).filter(Receipt.id == conflict_id).first()
        if conflict_receipt:
            conflicts.append({
                "receipt_id": conflict_receipt.id,
                "intent_id": conflict_receipt.intent_id,
                "txid": conflict_receipt.txid,
                "status": conflict_receipt.status.value,
                "utxo_fingerprint": conflict_receipt.utxo_fingerprint,
                "issued_at_unix": conflict_receipt.issued_at_unix,
            })
    
    return {
        "receipt_id": receipt_id,
        "status": receipt.status.value,
        "utxo_fingerprint": receipt.utxo_fingerprint,
        "has_conflicts": len(conflicts) > 0,
        "conflict_count": len(conflicts),
        "conflicts": conflicts,
        "status_reason": receipt.status_reason,
    }


def list_receipts(db: Session) -> list[dict]:
    receipts = db.query(Receipt).order_by(Receipt.created_at.desc()).all()
    return [_receipt_to_dict(r, _reconstruct_fields(r)) for r in receipts]


def refresh_receipt(db: Session, receipt_id: str) -> dict:
    """Re-check inclusion status of a receipt against the chain."""
    receipt = db.query(Receipt).filter(Receipt.id == receipt_id).first()
    if not receipt:
        raise ValueError(f"Receipt not found: {receipt_id}")

    # Already terminal
    if receipt.status in (ReceiptStatus.FULFILLED, ReceiptStatus.VIOLATED, ReceiptStatus.EQUIVOCATED, ReceiptStatus.ANCHOR_REORGED):
        fields = _reconstruct_fields(receipt)
        return _receipt_to_dict(receipt, fields)

    rpc = get_rpc()
    settings = get_settings()
    
    # MILESTONE 2: Check for anchor reorg
    if settings.enable_reorg_detection and receipt.anchor_height is not None:
        try:
            active_hash_at_anchor = rpc.getblockhash(receipt.anchor_height)
            if active_hash_at_anchor != receipt.anchor_bestblockhash:
                # Anchor block is no longer in active chain
                receipt.status = ReceiptStatus.ANCHOR_REORGED
                receipt.violation_reason = f"Anchor reorg detected: active chain diverged at height {receipt.anchor_height}"
                proof_data = {
                    "reorg_detected": True,
                    "anchor_height": receipt.anchor_height,
                    "anchor_bestblockhash": receipt.anchor_bestblockhash,
                    "active_hash_at_anchor": active_hash_at_anchor,
                }
                receipt.proof_data = json.dumps(proof_data)
                _neutralize_bond(db, receipt, proof_data)
                logger.warning(f"Receipt ANCHOR_REORGED: {receipt.id}, height={receipt.anchor_height}")
                db.commit()
                db.refresh(receipt)
                fields = _reconstruct_fields(receipt)
                return _receipt_to_dict(receipt, fields)
        except BitcoinRPCError as e:
            logger.warning(f"Failed to check anchor reorg for receipt {receipt.id}: {e}")

    wallet = get_wallet()
    current_height = rpc.getblockcount()

    # Check tx confirmation
    confirmation = wallet.get_tx_confirmation(receipt.txid)

    if confirmation and confirmation.get("confirmed"):
        included_height = confirmation["block_height"]
        if included_height <= receipt.valid_until_height:
            # Fulfilled!
            receipt.status = ReceiptStatus.FULFILLED
            receipt.included_block_hash = confirmation["blockhash"]
            receipt.included_height = included_height
            _release_bond(db, receipt)
            logger.info(f"Receipt FULFILLED: {receipt.id}, block={included_height}")
        else:
            # Confirmed but outside validity window
            receipt.status = ReceiptStatus.VIOLATED
            receipt.violation_height = current_height
            receipt.violation_reason = (
                f"TX confirmed at height {included_height} "
                f"but validity window ended at {receipt.valid_until_height}"
            )
            _slash_bond(db, receipt)
            logger.info(f"Receipt VIOLATED (late inclusion): {receipt.id}")
    elif current_height > receipt.valid_until_height:
        # Expired without confirmation
        receipt.status = ReceiptStatus.VIOLATED
        receipt.violation_height = current_height
        receipt.violation_reason = (
            f"TX not confirmed by expiry height {receipt.valid_until_height}; "
            f"current height is {current_height}"
        )
        _slash_bond(db, receipt)
        logger.info(f"Receipt VIOLATED (expired): {receipt.id}")
    elif confirmation and confirmation.get("in_mempool"):
        receipt.status = ReceiptStatus.BROADCAST

    db.commit()
    db.refresh(receipt)

    fields = _reconstruct_fields(receipt)
    return _receipt_to_dict(receipt, fields)


# ---------- Verification ----------


def verify_receipt(db: Session, receipt_id: str) -> dict:
    """Full cryptographic verification + chain state check."""
    receipt = db.query(Receipt).filter(Receipt.id == receipt_id).first()
    if not receipt:
        raise ValueError(f"Receipt not found: {receipt_id}")

    rpc = get_rpc()
    current_height = rpc.getblockcount()

    fields = _reconstruct_fields(receipt)
    message_bytes = fields.to_message_bytes()

    # 1. Verify commitment hash
    expected_hash = fields.commitment_hash()
    hash_valid = expected_hash == receipt.commitment_hash

    # 2. Verify signature
    sig_valid = verify_signature(receipt.miner_pubkey_hex, message_bytes, receipt.signature)

    # 3. Check chain state
    refreshed = refresh_receipt(db, receipt_id)

    # Determine overall status
    if not hash_valid:
        verification_status = "INVALID"
        reasons = ["Commitment hash mismatch"]
    elif not sig_valid:
        verification_status = "INVALID"
        reasons = ["Signature verification failed"]
    elif refreshed["status"] == "FULFILLED":
        verification_status = "FULFILLED"
        reasons = [
            f"TX included in block {refreshed['proofs'].get('included_height')} "
            f"within validity window"
        ]
    elif refreshed["status"] == "VIOLATED":
        verification_status = "VIOLATED"
        reasons = [refreshed["proofs"].get("violation_reason", "Unknown violation")]
    elif refreshed["status"] == "EQUIVOCATED":
        verification_status = "EQUIVOCATED"
        reasons = [refreshed.get("status_reason", "Equivocation detected")]
    elif refreshed["status"] == "ANCHOR_REORGED":
        verification_status = "INVALID_ON_THIS_TIP"
        reasons = [refreshed.get("proofs", {}).get("violation_reason", "Anchor block reorged")]
    else:
        verification_status = "VALID"
        reasons = [
            f"Signature valid; TX pending; validity window ends at height "
            f"{receipt.valid_until_height} (current: {current_height})"
        ]

    return {
        "receipt_id": receipt_id,
        "verification_status": verification_status,
        "commitment_hash_valid": hash_valid,
        "signature_valid": sig_valid,
        "receipt_status": refreshed["status"],
        "current_height": current_height,
        "valid_until_height": receipt.valid_until_height,
        "reasons": reasons,
        "proofs": refreshed.get("proofs", {}),
        "economic": refreshed.get("economic", {}),
        "message_fields": fields.to_dict(),
        "canonical_message": fields.to_message_string(),
    }


# ---------- Miner operations ----------


def get_miners(db: Session) -> list[dict]:
    miners = db.query(MinerLedger).all()
    return [_ledger_to_dict(m) for m in miners]


def _ledger_to_dict(ledger: MinerLedger) -> dict:
    """Convert MinerLedger to API response dict."""
    available = ledger.bond_capacity_sats - ledger.reserved_bond - ledger.slashed_bond
    return {
        "miner_id": ledger.miner_id,
        "pubkey_hex": ledger.pubkey_hex,
        "total_bond": ledger.total_bond,
        "reserved_bond": ledger.reserved_bond,
        "available_bond": available,
        "slashed_bond": ledger.slashed_bond,
        "bond_capacity_sats": ledger.bond_capacity_sats,
        "reputation": ledger.reputation,
        "receipts_issued": ledger.receipts_issued,
        "receipts_fulfilled": ledger.receipts_fulfilled,
        "receipts_violated": ledger.receipts_violated,
        "receipts_equivocated": ledger.receipts_equivocated,
    }


# ---------- Internal helpers ----------


def _ensure_miner(db: Session, miner_id: str) -> MinerLedger:
    """Create miner ledger entry if not exists."""
    settings = get_settings()
    key_mgr = get_key_manager()
    pubkey_hex = key_mgr.get_pubkey_hex(miner_id)

    ledger = db.query(MinerLedger).filter(MinerLedger.miner_id == miner_id).first()
    if not ledger:
        ledger = MinerLedger(
            miner_id=miner_id,
            pubkey_hex=pubkey_hex,
            total_bond=settings.initial_miner_bond,
        )
        db.add(ledger)
        db.commit()
        db.refresh(ledger)
        logger.info(f"Miner registered: {miner_id}, bond={settings.initial_miner_bond}")
    return ledger


def _reserve_bond(db: Session, miner_id: str, amount: int) -> None:
    """Reserve bond for preconfirmation. Raises InsufficientBondError if capacity exhausted."""
    settings = get_settings()
    ledger = db.query(MinerLedger).filter(MinerLedger.miner_id == miner_id).first()
    if ledger:
        if settings.enable_bond_capacity:
            # MILESTONE 3: Check against capacity
            available = ledger.bond_capacity_sats - ledger.reserved_bond - ledger.slashed_bond
        else:
            # Legacy: check against total_bond
            available = ledger.total_bond - ledger.reserved_bond - ledger.slashed_bond
        
        if available < amount:
            # Log refusal event
            event = LedgerEvent(
                miner_id=miner_id,
                receipt_id="N/A",
                event_type="ISSUANCE_REFUSED",
                amount=amount,
                balance_after=ledger.total_bond - ledger.reserved_bond - ledger.slashed_bond,
                reason=f"Insufficient bond capacity: available={available}, required={amount}",
                evidence=json.dumps({"available": available, "required": amount, "capacity": ledger.bond_capacity_sats}),
            )
            db.add(event)
            db.commit()
            raise InsufficientBondError(available, amount, miner_id)
        
        ledger.reserved_bond += amount
        db.commit()


def _release_bond(db: Session, receipt: Receipt) -> None:
    """Release bond on fulfillment."""
    ledger = db.query(MinerLedger).filter(MinerLedger.miner_id == receipt.miner_id).first()
    if ledger and receipt.bond_reserved > 0:
        ledger.reserved_bond -= receipt.bond_reserved
        ledger.receipts_fulfilled += 1
        receipt.bond_released = receipt.bond_reserved
        event = LedgerEvent(
            miner_id=receipt.miner_id,
            receipt_id=receipt.id,
            event_type="RELEASE",
            amount=receipt.bond_reserved,
            balance_after=ledger.total_bond - ledger.reserved_bond - ledger.slashed_bond,
            reason=f"Bond released: receipt {receipt.id} fulfilled",
        )
        db.add(event)
        db.commit()


def _slash_bond(db: Session, receipt: Receipt) -> None:
    """Slash bond on violation."""
    ledger = db.query(MinerLedger).filter(MinerLedger.miner_id == receipt.miner_id).first()
    if ledger and receipt.bond_reserved > 0:
        ledger.reserved_bond -= receipt.bond_reserved
        ledger.slashed_bond += receipt.bond_reserved
        ledger.receipts_violated += 1
        receipt.bond_slashed = receipt.bond_reserved
        event = LedgerEvent(
            miner_id=receipt.miner_id,
            receipt_id=receipt.id,
            event_type="SLASH",
            amount=receipt.bond_reserved,
            balance_after=ledger.total_bond - ledger.reserved_bond - ledger.slashed_bond,
            reason=f"Bond slashed: receipt {receipt.id} violated — {receipt.violation_reason}",
        )
        db.add(event)
        db.commit()


def _slash_for_equivocation(db: Session, receipt: Receipt, ledger: MinerLedger | None = None) -> None:
    """Slash bond for equivocation (double penalty)."""
    if not ledger:
        ledger = db.query(MinerLedger).filter(MinerLedger.miner_id == receipt.miner_id).first()
    
    if ledger and receipt.bond_reserved > 0:
        # Equivocation penalty: 2x base bond (or base + additional penalty)
        # For simplicity: slash the reserved bond immediately
        slash_amount = receipt.bond_reserved
        ledger.reserved_bond -= slash_amount
        ledger.slashed_bond += slash_amount
        receipt.bond_slashed = slash_amount
        
        # Reduce reputation
        ledger.reputation = max(0.0, ledger.reputation - 0.1)
        
        event = LedgerEvent(
            miner_id=receipt.miner_id,
            receipt_id=receipt.id,
            event_type="EQUIVOCATION",
            amount=slash_amount,
            balance_after=ledger.total_bond - ledger.reserved_bond - ledger.slashed_bond,
            reason=f"Equivocation detected: receipt {receipt.id} conflicts with others",
        )
        db.add(event)
        logger.warning(
            f"Slashed {slash_amount} sats from {receipt.miner_id} for equivocation (receipt {receipt.id})"
        )
        db.commit()


def _neutralize_bond(db: Session, receipt: Receipt, evidence: dict) -> None:
    """Release bond on anchor reorg (not a slash, just neutralize)."""
    ledger = db.query(MinerLedger).filter(MinerLedger.miner_id == receipt.miner_id).first()
    if ledger and receipt.bond_reserved > 0:
        ledger.reserved_bond -= receipt.bond_reserved
        receipt.bond_released = receipt.bond_reserved
        event = LedgerEvent(
            miner_id=receipt.miner_id,
            receipt_id=receipt.id,
            event_type="ANCHOR_NEUTRALIZED",
            amount=receipt.bond_reserved,
            balance_after=ledger.total_bond - ledger.reserved_bond - ledger.slashed_bond,
            reason=f"Anchor reorg detected: receipt {receipt.id} anchor no longer valid",
            evidence=json.dumps(evidence),
        )
        db.add(event)
        logger.info(f"Neutralized bond for receipt {receipt.id} due to anchor reorg")
        db.commit()


def topup_miner_capacity(db: Session, miner_id: str, amount_sats: int) -> dict:
    """Top up miner bond capacity (DEMO only, feature-flagged)."""
    settings = get_settings()
    if not settings.enable_demo_topup:
        raise ValueError("Top-up feature is disabled")
    
    ledger = db.query(MinerLedger).filter(MinerLedger.miner_id == miner_id).first()
    if not ledger:
        raise ValueError(f"Miner not found: {miner_id}")
    
    old_capacity = ledger.bond_capacity_sats
    ledger.bond_capacity_sats += amount_sats
    
    event = LedgerEvent(
        miner_id=miner_id,
        receipt_id="N/A",
        event_type="TOPUP",
        amount=amount_sats,
        balance_after=ledger.total_bond - ledger.reserved_bond - ledger.slashed_bond,
        reason=f"Capacity topped up: {old_capacity} → {ledger.bond_capacity_sats}",
        evidence=json.dumps({"old_capacity": old_capacity, "new_capacity": ledger.bond_capacity_sats}),
    )
    db.add(event)
    db.commit()
    db.refresh(ledger)
    
    logger.info(f"Topped up miner {miner_id} capacity by {amount_sats} sats")
    return _ledger_to_dict(ledger)


def _reconstruct_fields(receipt: Receipt) -> CommitmentFields:
    """Reconstruct CommitmentFields from a stored Receipt."""
    return CommitmentFields(
        miner_id=receipt.miner_id,
        miner_pubkey_hex=receipt.miner_pubkey_hex,
        chain_anchor_bestblockhash=receipt.chain_anchor_bestblockhash,
        chain_anchor_height=receipt.chain_anchor_height,
        txid=receipt.txid,
        valid_from_height=receipt.valid_from_height,
        valid_until_height=receipt.valid_until_height,
        issued_at_unix=receipt.issued_at_unix,
        policy_flags=receipt.policy_flags,
    )


def _receipt_to_dict(receipt: Receipt, fields: CommitmentFields) -> dict:
    """Convert a Receipt ORM object to API response dict."""
    proof_data = json.loads(receipt.proof_data) if receipt.proof_data else {}
    return {
        "receipt_id": receipt.id,
        "intent_id": receipt.intent_id,
        "commitment_hash": receipt.commitment_hash,
        "signature": receipt.signature,
        "txid": receipt.txid,
        "status": receipt.status.value,
        "status_reason": receipt.status_reason,
        "utxo_fingerprint": receipt.utxo_fingerprint,
        "conflict_receipt_ids": json.loads(receipt.conflict_receipt_ids) if receipt.conflict_receipt_ids else [],
        "message_fields": fields.to_dict(),
        "proofs": {
            "included_block_hash": receipt.included_block_hash,
            "included_height": receipt.included_height,
            "violation_height": receipt.violation_height,
            "violation_reason": receipt.violation_reason,
            **proof_data,
        },
        "economic": {
            "bond_reserved": receipt.bond_reserved,
            "bond_released": receipt.bond_released,
            "bond_slashed": receipt.bond_slashed,
        },
        "created_at": receipt.created_at.isoformat() if receipt.created_at else None,
        "updated_at": receipt.updated_at.isoformat() if receipt.updated_at else None,
    }
