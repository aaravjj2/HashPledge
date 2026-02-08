"""
Unit tests for reorg detection and bond neutralization (MILESTONE 2).

Tests database schema changes, status handling, and evidence storage.
Simple unit tests without complex service mocking.
"""

import pytest
import json
from datetime import datetime

from app.db.models import Receipt, LedgerEvent, ReceiptStatus, MinerLedger
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.models import Base


@pytest.fixture
def db():
    """In-memory SQLite session."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    # Create test miner
    miner = MinerLedger(
        miner_id="miner-test",
        pubkey_hex="03" + "a" * 64,
        bond_capacity_sats=100000,
        reputation=1.0,
    )
    session.add(miner)
    session.commit()
    
    yield session
    session.close()


def test_receipt_stores_anchor_data(db):
    """Receipt persists anchor block information."""
    receipt = Receipt(
        id="r1",
        intent_id="intent1",
        txid="tx" * 32,
        miner_id="miner-test",
        miner_pubkey_hex="03" + "a" * 64,
        status=ReceiptStatus.ISSUED,
        commitment_hash="hash" * 16,
        signature="sig" * 16,
        chain_anchor_bestblockhash="abc123" * 8,
        chain_anchor_height=105,
        valid_from_height=105,
        valid_until_height=115,
        issued_at_unix=1700000000,
    )
    db.add(receipt)
    db.commit()
    
    saved = db.query(Receipt).first()
    assert saved.chain_anchor_height == 105


def test_receipt_anchor_reorged_status(db):
    """Receipt can be marked ANCHOR_REORGED."""
    receipt = Receipt(
        id="r_reorg",
        intent_id="intent2",
        txid="tx" * 32,
        miner_id="miner-test",
        miner_pubkey_hex="03" + "b" * 64,
        status=ReceiptStatus.ANCHOR_REORGED,
        commitment_hash="h" * 64,
        signature="s" * 64,
        chain_anchor_bestblockhash="abc" * 21,
        chain_anchor_height=100,
        valid_from_height=100,
        valid_until_height=110,
        issued_at_unix=1700000000,
    )
    db.add(receipt)
    db.commit()
    
    assert db.query(Receipt).filter_by(status=ReceiptStatus.ANCHOR_REORGED).count() == 1


def test_proof_data_field_stores_reorg_evidence(db):
    """proof_data field stores reorg detection evidence."""
    proof = {
        "reorg_detected": True,
        "anchor_height": 105,
        "anchor_bestblockhash": "old",
        "active_hash_at_anchor": "new",
    }
    
    receipt = Receipt(
        id="r_proof",
        intent_id="intent3",
        txid="tx" * 32,
        miner_id="miner-test",
        miner_pubkey_hex="03" + "c" * 64,
        status=ReceiptStatus.ANCHOR_REORGED,
        commitment_hash="h" * 64,
        signature="s" * 64,
        chain_anchor_bestblockhash="def" * 21,
        chain_anchor_height=105,
        valid_from_height=105,
        valid_until_height=115,
        issued_at_unix=1700000000,
        proof_data=json.dumps(proof),
    )
    db.add(receipt)
    db.commit()
    
    saved = db.query(Receipt).first()
    saved_proof = json.loads(saved.proof_data)
    assert saved_proof["reorg_detected"] is True


def test_bond_neutralized_not_slashed(db):
    """Reorged receipt shows bond released, not slashed."""
    receipt = Receipt(
        id="r_neutral",
        intent_id="intent4",
        txid="tx" * 32,
        miner_id="miner-test",
        miner_pubkey_hex="03" + "d" * 64,
        status=ReceiptStatus.ANCHOR_REORGED,
        commitment_hash="h" * 64,
        signature="s" * 64,
        chain_anchor_bestblockhash="ghi" * 21,
        chain_anchor_height=106,
        valid_from_height=106,
        valid_until_height=116,
        issued_at_unix=1700000000,
        bond_released=10000,
        bond_slashed=0,
    )
    db.add(receipt)
    db.commit()
    
    saved = db.query(Receipt).first()
    assert saved.bond_released > 0
    assert saved.bond_slashed == 0


def test_ledger_event_anchor_neutralized(db):
    """Ledger stores ANCHOR_NEUTRALIZED events."""
    evt = LedgerEvent(
        miner_id="miner-test",
        receipt_id="r1",
        event_type="ANCHOR_NEUTRALIZED",
        amount=10000,
        balance_after=100000,
        evidence=json.dumps({"reason": "reorg"}),
    )
    db.add(evt)
    db.commit()
    
    saved = db.query(LedgerEvent).filter_by(event_type="ANCHOR_NEUTRALIZED").first()
    assert saved.amount == 10000


def test_event_type_field_length(db):
    """event_type supports long strings like ANCHOR_NEUTRALIZED."""
    long_type = "ISSUANCE_REFUSED"  # 17 chars
    evt = LedgerEvent(
        miner_id="miner-test",
        receipt_id="r2",
        event_type=long_type,
        amount=0,
        balance_after=0,
        evidence="{}",
    )
    db.add(evt)
    db.commit()
    
    assert db.query(LedgerEvent).filter_by(event_type=long_type).count() == 1
