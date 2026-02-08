"""Tests for canonical message encoding and commitment hashing."""

import hashlib

from app.preconfirm.encoding import DOMAIN_SEPARATOR, CommitmentFields, compute_policy_flags


def _sample_fields() -> CommitmentFields:
    return CommitmentFields(
        miner_id="miner-1",
        miner_pubkey_hex="02" + "ab" * 32,
        chain_anchor_bestblockhash="00" * 32,
        chain_anchor_height=100,
        txid="ff" * 32,
        valid_from_height=100,
        valid_until_height=102,
        issued_at_unix=1700000000,
        policy_flags="AUTO_BROADCAST",
    )


class TestCommitmentFields:
    def test_domain_separator(self):
        assert DOMAIN_SEPARATOR == "HASHPLEDGE_PRECONF_V1"

    def test_message_bytes_deterministic(self):
        """Same fields must always produce identical bytes."""
        f1 = _sample_fields()
        f2 = _sample_fields()
        assert f1.to_message_bytes() == f2.to_message_bytes()

    def test_message_bytes_format(self):
        """Message must be newline-separated with domain prefix."""
        fields = _sample_fields()
        msg = fields.to_message_string()
        lines = msg.split("\n")
        assert len(lines) == 10
        assert lines[0] == DOMAIN_SEPARATOR
        assert lines[1] == "miner-1"
        assert lines[4] == "100"  # chain_anchor_height
        assert lines[6] == "100"  # valid_from_height
        assert lines[7] == "102"  # valid_until_height
        assert lines[8] == "1700000000"  # issued_at_unix
        assert lines[9] == "AUTO_BROADCAST"

    def test_commitment_hash_deterministic(self):
        """Same fields must always produce the same hash."""
        f1 = _sample_fields()
        f2 = _sample_fields()
        assert f1.commitment_hash() == f2.commitment_hash()

    def test_commitment_hash_is_sha256(self):
        """Hash must match raw SHA256 of message bytes."""
        fields = _sample_fields()
        expected = hashlib.sha256(fields.to_message_bytes()).hexdigest()
        assert fields.commitment_hash() == expected

    def test_commitment_hash_changes_with_fields(self):
        """Different inputs must produce different hashes."""
        f1 = _sample_fields()
        f2 = CommitmentFields(
            miner_id="miner-2",  # Changed
            miner_pubkey_hex="02" + "ab" * 32,
            chain_anchor_bestblockhash="00" * 32,
            chain_anchor_height=100,
            txid="ff" * 32,
            valid_from_height=100,
            valid_until_height=102,
            issued_at_unix=1700000000,
            policy_flags="AUTO_BROADCAST",
        )
        assert f1.commitment_hash() != f2.commitment_hash()

    def test_to_dict_roundtrip(self):
        """to_dict must contain all fields needed to reconstruct message."""
        fields = _sample_fields()
        d = fields.to_dict()
        assert d["domain"] == DOMAIN_SEPARATOR
        assert d["miner_id"] == "miner-1"
        assert d["chain_anchor_height"] == 100
        assert d["txid"] == "ff" * 32
        assert d["policy_flags"] == "AUTO_BROADCAST"

    def test_no_trailing_newline(self):
        """Message must not end with a newline."""
        fields = _sample_fields()
        msg = fields.to_message_bytes()
        assert not msg.endswith(b"\n")

    def test_height_integer_encoding(self):
        """Heights must be decimal ASCII, not hex or padded."""
        fields = CommitmentFields(
            miner_id="m",
            miner_pubkey_hex="02" + "00" * 32,
            chain_anchor_bestblockhash="00" * 32,
            chain_anchor_height=999999,
            txid="aa" * 32,
            valid_from_height=999999,
            valid_until_height=1000001,
            issued_at_unix=0,
            policy_flags="",
        )
        msg = fields.to_message_string()
        assert "999999" in msg
        assert "1000001" in msg


class TestPolicyFlags:
    def test_auto_broadcast(self):
        assert compute_policy_flags(auto_broadcast=True, simulate_noncompliance=False) == "AUTO_BROADCAST"

    def test_no_broadcast_on_noncompliance(self):
        assert compute_policy_flags(auto_broadcast=True, simulate_noncompliance=True) == "NO_BROADCAST"

    def test_no_broadcast_when_disabled(self):
        assert compute_policy_flags(auto_broadcast=False, simulate_noncompliance=False) == "NO_BROADCAST"
