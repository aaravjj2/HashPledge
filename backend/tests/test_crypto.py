"""Tests for secp256k1 ECDSA signing and verification."""

import hashlib
import os
import tempfile

from coincurve import PrivateKey

from app.preconfirm.crypto import MinerKeyManager, sign_commitment, verify_signature
from app.preconfirm.encoding import CommitmentFields


def _sample_message() -> bytes:
    fields = CommitmentFields(
        miner_id="test-miner",
        miner_pubkey_hex="02" + "ab" * 32,
        chain_anchor_bestblockhash="00" * 32,
        chain_anchor_height=50,
        txid="dd" * 32,
        valid_from_height=50,
        valid_until_height=52,
        issued_at_unix=1700000000,
        policy_flags="AUTO_BROADCAST",
    )
    return fields.to_message_bytes()


class TestSignAndVerify:
    def test_sign_produces_hex(self):
        pk = PrivateKey()
        msg = _sample_message()
        sig = sign_commitment(pk, msg)
        # Must be valid hex
        bytes.fromhex(sig)
        # DER signatures are 70-73 bytes typically → 140-146 hex chars
        assert 100 <= len(sig) <= 160

    def test_verify_valid_signature(self):
        pk = PrivateKey()
        pub_hex = pk.public_key.format(compressed=True).hex()
        msg = _sample_message()
        sig = sign_commitment(pk, msg)
        assert verify_signature(pub_hex, msg, sig) is True

    def test_verify_rejects_wrong_key(self):
        pk1 = PrivateKey()
        pk2 = PrivateKey()
        pub2_hex = pk2.public_key.format(compressed=True).hex()
        msg = _sample_message()
        sig = sign_commitment(pk1, msg)
        # Signature from pk1 should not verify with pk2
        assert verify_signature(pub2_hex, msg, sig) is False

    def test_verify_rejects_tampered_message(self):
        pk = PrivateKey()
        pub_hex = pk.public_key.format(compressed=True).hex()
        msg = _sample_message()
        sig = sign_commitment(pk, msg)
        # Tamper message
        tampered = msg + b"TAMPERED"
        assert verify_signature(pub_hex, tampered, sig) is False

    def test_verify_rejects_invalid_signature(self):
        pk = PrivateKey()
        pub_hex = pk.public_key.format(compressed=True).hex()
        msg = _sample_message()
        # Random bytes as signature
        bad_sig = os.urandom(72).hex()
        assert verify_signature(pub_hex, msg, bad_sig) is False

    def test_deterministic_signing(self):
        """Same key + message should produce the same signature (RFC 6979)."""
        secret = os.urandom(32)
        pk = PrivateKey(secret)
        msg = _sample_message()
        sig1 = sign_commitment(pk, msg)
        sig2 = sign_commitment(PrivateKey(secret), msg)
        assert sig1 == sig2

    def test_sign_is_over_sha256(self):
        """Verify that the signature is over SHA256 of the message, not raw message."""
        pk = PrivateKey()
        msg = _sample_message()
        digest = hashlib.sha256(msg).digest()
        # Sign directly using coincurve's low-level API
        sig_direct = pk.sign(digest, hasher=None)
        sig_our = bytes.fromhex(sign_commitment(pk, msg))
        assert sig_direct == sig_our


class TestMinerKeyManager:
    def test_generate_and_persist(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mgr = MinerKeyManager(tmpdir)
            pk1, pub1 = mgr.get_or_create_key("test-miner")

            # Re-instantiate to verify persistence
            mgr2 = MinerKeyManager(tmpdir)
            pk2, pub2 = mgr2.get_or_create_key("test-miner")

            assert pk1.secret == pk2.secret
            assert pub1.format() == pub2.format()

    def test_different_miners_different_keys(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mgr = MinerKeyManager(tmpdir)
            _, pub1 = mgr.get_or_create_key("miner-a")
            _, pub2 = mgr.get_or_create_key("miner-b")
            assert pub1.format() != pub2.format()

    def test_pubkey_hex_compressed(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mgr = MinerKeyManager(tmpdir)
            hex_key = mgr.get_pubkey_hex("miner-x")
            assert len(hex_key) == 66  # 33 bytes compressed
            assert hex_key.startswith("02") or hex_key.startswith("03")
