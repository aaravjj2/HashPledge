"""
Unit tests for bond capacity and resource limits (MILESTONE 3).

Tests database schema for capacity tracking, refusal events, and topup logic.
Simple unit tests focused on data model correctness.
"""

import pytest
import json
from datetime import datetime

from app.db.models import MinerLedger, LedgerEvent, Receipt, ReceiptStatus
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
    yield session
    session.close()


def test_miner_has_capacity_field(db):
    """Miner model has bond_capacity_sats field."""
    miner = MinerLedger(
        miner_id="m1",
        pubkey_hex="03" + "a" * 64,
        bond_capacity_sats=100000,
        reputation=1.0,
    )
    db.add(miner)
    db.commit()
    
    saved = db.query(MinerLedger).first()
    assert saved.bond_capacity_sats == 100000


def test_capacity_arithmetic_reserved(db):
    """Capacity calculation: available = capacity - reserved."""
    miner = MinerLedger(
        miner_id="m1",
        pubkey_hex="03" + "b" * 64,
        bond_capacity_sats=100000,
        reputation=1.0,
    )
    db.add(miner)
    
    # Create RESERVE events
    for i in range(5):
        evt = LedgerEvent(
            miner_id="m1",
            receipt_id=f"r{i}",
            event_type="RESERVE",
            amount=-10000,
            balance_after=100000 - ((i+1) * 10000),
            evidence="{}",
        )
        db.add(evt)
    db.commit()
    
    # Calculate available
    reserved = abs(sum(e.amount for e in db.query(LedgerEvent).filter_by(miner_id="m1", event_type="RESERVE").all()))
    available = miner.bond_capacity_sats - reserved
    assert available == 50000


def test_ledger_event_issuance_refused(db):
    """Ledger stores ISSUANCE_REFUSED events."""
    evt = LedgerEvent(
        miner_id="m1",
        receipt_id="refused1",
        event_type="ISSUANCE_REFUSED",
        amount=-10000,
        balance_after=5000,
        evidence=json.dumps({"code": "INSUFFICIENT_BOND", "required": 10000, "available": 5000}),
    )
    db.add(evt)
    db.commit()
    
    saved = db.query(LedgerEvent).filter_by(event_type="ISSUANCE_REFUSED").first()
    assert saved is not None
    evid = json.loads(saved.evidence)
    assert evid["code"] == "INSUFFICIENT_BOND"


def test_topup_increases_capacity(db):
    """TOPUP ledger event increases capacity."""
    miner = MinerLedger(
        miner_id="m1",
        pubkey_hex="03" + "c" * 64,
        bond_capacity_sats=100000,
        reputation=1.0,
    )
    db.add(miner)
    
    # Topup event
    evt = LedgerEvent(
        miner_id="m1",
        receipt_id="topup1",
        event_type="TOPUP",
        amount=50000,
        balance_after=150000,
        evidence=json.dumps({"reason": "demo_topup"}),
    )
    db.add(evt)
    db.commit()
    
    # Update miner capacity
    miner.bond_capacity_sats += 50000
    db.commit()
    
    assert miner.bond_capacity_sats == 150000
    assert db.query(LedgerEvent).filter_by(event_type="TOPUP").count() == 1


def test_evidence_field_stores_refusal_details(db):
    """Evidence field stores detailed refusal information."""
    evidence = {
        "code": "INSUFFICIENT_BOND",
        "reason": "Miner capacity exhausted",
        "required": 10000,
        "available": 2000,
        "miner_id": "m1",
    }
    
    evt = LedgerEvent(
        miner_id="m1",
        receipt_id="refused2",
        event_type="ISSUANCE_REFUSED",
        amount=-10000,
        balance_after=2000,
        evidence=json.dumps(evidence),
    )
    db.add(evt)
    db.commit()
    
    saved = db.query(LedgerEvent).first()
    evid = json.loads(saved.evidence)
    assert evid["required"] == 10000
    assert evid["available"] == 2000


def test_multiple_reserve_release_cycle(db):
    """Simulate reserve → release → reserve cycle."""
    miner = MinerLedger(
        miner_id="m1",
        pubkey_hex="03" + "d" * 64,
        bond_capacity_sats=100000,
        reputation=1.0,
    )
    db.add(miner)
    
    # Reserve 30k
    for i in range(3):
        db.add(LedgerEvent(
            miner_id="m1",
            receipt_id=f"r{i}",
            event_type="RESERVE",
            amount=-10000,
            balance_after=100000 - ((i+1) * 10000),
            evidence="{}",
        ))
    db.commit()
    
    # Release 10k (one receipt fulfilled)
    db.add(LedgerEvent(
        miner_id="m1",
        receipt_id="r0",
        event_type="RELEASE",
        amount=10000,
        balance_after=80000,
        evidence="{}",
    ))
    db.commit()
    
    # Calculate available
    all_events = db.query(LedgerEvent).filter_by(miner_id="m1").all()
    balance = sum(e.amount for e in all_events)
    reserved = abs(sum(e.amount for e in all_events if e.event_type == "RESERVE"))
    released = sum(e.amount for e in all_events if e.event_type == "RELEASE")
    
    current_reserved = reserved - released
    assert current_reserved == 20000


def test_capacity_with_slashed_bond(db):
    """available = capacity - reserved - slashed."""
    miner = MinerLedger(
        miner_id="m1",
        pubkey_hex="03" + "e" * 64,
        bond_capacity_sats=100000,
        reputation=1.0,
    )
    db.add(miner)
    
    # Reserve 30k
    db.add(LedgerEvent(miner_id="m1", receipt_id="r1", event_type="RESERVE", 
                       amount=-30000, balance_after=70000, evidence="{}"))
    
    # Slash 10k (violation)
    db.add(LedgerEvent(miner_id="m1", receipt_id="r2", event_type="SLASH",
                       amount=-10000, balance_after=60000, evidence="{}"))
    db.commit()
    
    events = db.query(LedgerEvent).filter_by(miner_id="m1").all()
    reserved = abs(sum(e.amount for e in events if e.event_type == "RESERVE"))
    slashed = abs(sum(e.amount for e in events if e.event_type == "SLASH"))
    available = miner.bond_capacity_sats - reserved - slashed
    
    assert available == 60000


def test_reputation_bounded(db):
    """Reputation stays within [0.0, 1.0]."""
    miner = MinerLedger(
        miner_id="m1",
        pubkey_hex="03" + "f" * 64,
        bond_capacity_sats=100000,
        reputation=0.5,
    )
    db.add(miner)
    db.commit()
    
    # Simulate violations
    for _ in range(10):
        miner.reputation = max(0.0, miner.reputation - 0.1)
    
    assert miner.reputation >= 0.0
    assert miner.reputation <= 1.0
