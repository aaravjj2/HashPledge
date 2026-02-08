"""Tests for receipt lifecycle and ledger accounting.

These tests use an in-memory SQLite database and mock Bitcoin RPC calls.
"""

import time
import uuid
from unittest.mock import MagicMock, patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.db.models import (
    Base,
    Intent,
    IntentStatus,
    LedgerEvent,
    MinerLedger,
    Receipt,
    ReceiptStatus,
)


@pytest.fixture
def db():
    """Create a fresh in-memory SQLite session for each test."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = factory()
    yield session
    session.close()


def _make_intent(db: Session, txid: str = "aa" * 32) -> Intent:
    intent = Intent(
        id=str(uuid.uuid4()),
        recipient_address="bcrt1qtest",
        amount_sats=50000,
        fee_rate_sat_vb=5,
        tx_hex="deadbeef",
        txid=txid,
        created_height=100,
        anchor_bestblockhash="00" * 32,
        status=IntentStatus.CREATED,
    )
    db.add(intent)
    db.commit()
    return intent


def _make_miner(db: Session, miner_id: str = "miner-1", bond: int = 1_000_000) -> MinerLedger:
    ledger = MinerLedger(
        miner_id=miner_id,
        pubkey_hex="02" + "ab" * 32,
        total_bond=bond,
    )
    db.add(ledger)
    db.commit()
    return ledger


def _make_receipt(
    db: Session,
    intent_id: str,
    miner_id: str = "miner-1",
    status: ReceiptStatus = ReceiptStatus.ISSUED,
    valid_from: int = 100,
    valid_until: int = 102,
    bond: int = 10000,
) -> Receipt:
    receipt = Receipt(
        id=str(uuid.uuid4()),
        intent_id=intent_id,
        miner_id=miner_id,
        miner_pubkey_hex="02" + "ab" * 32,
        txid="aa" * 32,
        commitment_hash="cc" * 32,
        signature="dd" * 36,
        chain_anchor_bestblockhash="00" * 32,
        chain_anchor_height=100,
        valid_from_height=valid_from,
        valid_until_height=valid_until,
        issued_at_unix=int(time.time()),
        policy_flags="AUTO_BROADCAST",
        status=status,
        bond_reserved=bond,
    )
    db.add(receipt)
    db.commit()
    return receipt


class TestExpiryLogic:
    def test_receipt_within_window(self, db):
        """Receipt at height 101 with valid_until=102 is within window."""
        intent = _make_intent(db)
        receipt = _make_receipt(db, intent.id, valid_from=100, valid_until=102)
        # Simulate inclusion at height 101
        receipt.included_height = 101
        receipt.status = ReceiptStatus.FULFILLED
        db.commit()
        assert receipt.status == ReceiptStatus.FULFILLED
        assert receipt.included_height <= receipt.valid_until_height

    def test_receipt_at_boundary(self, db):
        """Receipt at exactly valid_until_height is within window."""
        intent = _make_intent(db)
        receipt = _make_receipt(db, intent.id, valid_from=100, valid_until=102)
        receipt.included_height = 102
        receipt.status = ReceiptStatus.FULFILLED
        db.commit()
        assert receipt.included_height <= receipt.valid_until_height

    def test_receipt_expired(self, db):
        """Receipt at height > valid_until is violated."""
        intent = _make_intent(db)
        receipt = _make_receipt(db, intent.id, valid_from=100, valid_until=102)
        current_height = 103
        assert current_height > receipt.valid_until_height
        receipt.status = ReceiptStatus.VIOLATED
        receipt.violation_height = current_height
        receipt.violation_reason = "Expired"
        db.commit()
        assert receipt.status == ReceiptStatus.VIOLATED


class TestLedgerAccounting:
    def test_reserve_bond(self, db):
        miner = _make_miner(db, bond=1_000_000)
        intent = _make_intent(db)
        receipt = _make_receipt(db, intent.id, bond=10000)

        miner.reserved_bond += 10000
        db.commit()

        assert miner.total_bond == 1_000_000
        assert miner.reserved_bond == 10000
        available = miner.total_bond - miner.reserved_bond - miner.slashed_bond
        assert available == 990_000

    def test_release_bond(self, db):
        miner = _make_miner(db, bond=1_000_000)
        miner.reserved_bond = 10000
        db.commit()

        intent = _make_intent(db)
        receipt = _make_receipt(db, intent.id, bond=10000)

        # Release
        miner.reserved_bond -= 10000
        receipt.bond_released = 10000
        receipt.status = ReceiptStatus.FULFILLED
        db.commit()

        assert miner.reserved_bond == 0
        assert receipt.bond_released == 10000
        available = miner.total_bond - miner.reserved_bond - miner.slashed_bond
        assert available == 1_000_000

    def test_slash_bond(self, db):
        miner = _make_miner(db, bond=1_000_000)
        miner.reserved_bond = 10000
        db.commit()

        intent = _make_intent(db)
        receipt = _make_receipt(db, intent.id, bond=10000)

        # Slash
        miner.reserved_bond -= 10000
        miner.slashed_bond += 10000
        receipt.bond_slashed = 10000
        receipt.status = ReceiptStatus.VIOLATED
        db.commit()

        assert miner.reserved_bond == 0
        assert miner.slashed_bond == 10000
        available = miner.total_bond - miner.reserved_bond - miner.slashed_bond
        assert available == 990_000

    def test_multiple_receipts_accounting(self, db):
        """Multiple receipts should correctly accumulate bond reservations."""
        miner = _make_miner(db, bond=100_000)

        for i in range(5):
            intent = _make_intent(db, txid=f"{i:064x}")
            receipt = _make_receipt(db, intent.id, bond=10000)
            miner.reserved_bond += 10000

        db.commit()
        assert miner.reserved_bond == 50000
        available = miner.total_bond - miner.reserved_bond - miner.slashed_bond
        assert available == 50000

    def test_insufficient_bond_detected(self, db):
        """Should detect when bond is insufficient."""
        miner = _make_miner(db, bond=15000)
        miner.reserved_bond = 10000
        db.commit()

        available = miner.total_bond - miner.reserved_bond - miner.slashed_bond
        required = 10000
        assert available < required  # Only 5000 available

    def test_ledger_event_tracking(self, db):
        """Ledger events should record all bond movements."""
        miner = _make_miner(db)
        intent = _make_intent(db)
        receipt = _make_receipt(db, intent.id, bond=10000)

        # Record events
        events = [
            LedgerEvent(
                miner_id="miner-1",
                receipt_id=receipt.id,
                event_type="RESERVE",
                amount=10000,
                balance_after=990000,
                reason="Bond reserved",
            ),
            LedgerEvent(
                miner_id="miner-1",
                receipt_id=receipt.id,
                event_type="SLASH",
                amount=10000,
                balance_after=990000,
                reason="Bond slashed",
            ),
        ]
        db.add_all(events)
        db.commit()

        all_events = db.query(LedgerEvent).filter(LedgerEvent.miner_id == "miner-1").all()
        assert len(all_events) == 2
        assert all_events[0].event_type == "RESERVE"
        assert all_events[1].event_type == "SLASH"
