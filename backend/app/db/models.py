"""SQLAlchemy models for HashPledge."""

from __future__ import annotations

import enum
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Enum, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class IntentStatus(str, enum.Enum):
    CREATED = "CREATED"
    BROADCAST = "BROADCAST"
    CONFIRMED = "CONFIRMED"


class ReceiptStatus(str, enum.Enum):
    ISSUED = "ISSUED"
    BROADCAST = "BROADCAST"
    FULFILLED = "FULFILLED"
    VIOLATED = "VIOLATED"
    EQUIVOCATED = "EQUIVOCATED"
    ANCHOR_REORGED = "ANCHOR_REORGED"


class Intent(Base):
    __tablename__ = "intents"

    id = Column(String(36), primary_key=True)
    recipient_address = Column(String(100), nullable=False)
    amount_sats = Column(Integer, nullable=False)
    fee_rate_sat_vb = Column(Integer, nullable=False, default=5)
    tx_hex = Column(Text, nullable=False)
    txid = Column(String(64), nullable=False, index=True)
    created_height = Column(Integer, nullable=False)
    anchor_bestblockhash = Column(String(64), nullable=False)
    status = Column(Enum(IntentStatus), nullable=False, default=IntentStatus.CREATED)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))


class Receipt(Base):
    __tablename__ = "receipts"

    id = Column(String(36), primary_key=True)
    intent_id = Column(String(36), nullable=False, index=True)
    miner_id = Column(String(50), nullable=False)
    miner_pubkey_hex = Column(String(66), nullable=False)
    txid = Column(String(64), nullable=False, index=True)
    commitment_hash = Column(String(64), nullable=False)
    signature = Column(Text, nullable=False)
    chain_anchor_bestblockhash = Column(String(64), nullable=False)
    chain_anchor_height = Column(Integer, nullable=False)
    valid_from_height = Column(Integer, nullable=False)
    valid_until_height = Column(Integer, nullable=False)
    issued_at_unix = Column(Integer, nullable=False)
    policy_flags = Column(String(200), nullable=False, default="")
    status = Column(Enum(ReceiptStatus), nullable=False, default=ReceiptStatus.ISSUED)
    # Equivocation detection
    utxo_fingerprint = Column(String(64), nullable=True, index=True)
    status_reason = Column(String(500), nullable=True)
    conflict_receipt_ids = Column(Text, nullable=True)  # JSON array of conflicting receipt IDs
    # Reorg handling
    anchor_bestblockhash = Column(String(64), nullable=True)  # Duplicate for verification
    anchor_height = Column(Integer, nullable=True)
    # Proof fields
    included_block_hash = Column(String(64), nullable=True)
    included_height = Column(Integer, nullable=True)
    violation_height = Column(Integer, nullable=True)
    violation_reason = Column(String(200), nullable=True)
    proof_data = Column(Text, nullable=True)  # JSON for reorg evidence, etc
    # Economics
    bond_reserved = Column(Integer, nullable=False, default=0)
    bond_released = Column(Integer, nullable=False, default=0)
    bond_slashed = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )


class MinerLedger(Base):
    __tablename__ = "miner_ledger"

    id = Column(Integer, primary_key=True, autoincrement=True)
    miner_id = Column(String(50), nullable=False, index=True)
    pubkey_hex = Column(String(66), nullable=False)
    total_bond = Column(Integer, nullable=False, default=1_000_000)
    reserved_bond = Column(Integer, nullable=False, default=0)
    slashed_bond = Column(Integer, nullable=False, default=0)
    # Bond capacity (MILESTONE 3)
    bond_capacity_sats = Column(Integer, nullable=False, default=100_000)
    reputation = Column(Float, nullable=False, default=1.0)  # 0.0 to 1.0
    # Statistics
    receipts_issued = Column(Integer, nullable=False, default=0)
    receipts_fulfilled = Column(Integer, nullable=False, default=0)
    receipts_violated = Column(Integer, nullable=False, default=0)
    receipts_equivocated = Column(Integer, nullable=False, default=0)


class LedgerEvent(Base):
    __tablename__ = "ledger_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    miner_id = Column(String(50), nullable=False, index=True)
    receipt_id = Column(String(36), nullable=False)
    event_type = Column(String(30), nullable=False)  # RESERVE, RELEASE, SLASH, EQUIVOCATION, ANCHOR_NEUTRALIZED, TOPUP, ISSUANCE_REFUSED
    amount = Column(Integer, nullable=False)
    balance_after = Column(Integer, nullable=False)
    reason = Column(String(200), nullable=True)
    evidence = Column(Text, nullable=True)  # JSON for reorg evidence, refusal details
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
