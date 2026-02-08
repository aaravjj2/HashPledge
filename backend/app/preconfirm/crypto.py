"""secp256k1 ECDSA cryptographic operations for preconfirmation receipts.

Uses the `coincurve` library (libsecp256k1 bindings) for:
- Key generation and persistence
- ECDSA signing over SHA256 message digests
- Signature verification

Signatures are DER-encoded for maximum compatibility with Bitcoin tooling.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

from coincurve import PrivateKey, PublicKey

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger("preconfirm.crypto")


class MinerKeyManager:
    """Manages secp256k1 key pairs for miner identities."""

    def __init__(self, key_dir: str | None = None):
        settings = get_settings()
        self.key_dir = Path(key_dir or settings.miner_key_path)
        self.key_dir.mkdir(parents=True, exist_ok=True)
        self._keys: dict[str, PrivateKey] = {}

    def get_or_create_key(self, miner_id: str) -> tuple[PrivateKey, PublicKey]:
        """Load or generate a key pair for the given miner ID."""
        if miner_id in self._keys:
            pk = self._keys[miner_id]
            return pk, PublicKey.from_secret(pk.secret)

        key_file = self.key_dir / f"{miner_id}.key"

        if key_file.exists():
            secret = key_file.read_bytes()
            pk = PrivateKey(secret)
            logger.info(f"Loaded existing key for miner '{miner_id}'")
        else:
            pk = PrivateKey()
            key_file.write_bytes(pk.secret)
            # Restrict permissions
            os.chmod(key_file, 0o600)
            logger.info(f"Generated new key for miner '{miner_id}'")

        self._keys[miner_id] = pk
        return pk, PublicKey.from_secret(pk.secret)

    def get_pubkey_hex(self, miner_id: str) -> str:
        """Get compressed public key hex for a miner."""
        _, pub = self.get_or_create_key(miner_id)
        return pub.format(compressed=True).hex()


def sign_commitment(private_key: PrivateKey, message_bytes: bytes) -> str:
    """Sign SHA256(message_bytes) with ECDSA secp256k1. Returns DER-encoded signature hex."""
    digest = hashlib.sha256(message_bytes).digest()
    signature = private_key.sign(digest, hasher=None)  # We pre-hash
    return signature.hex()


def verify_signature(pubkey_hex: str, message_bytes: bytes, signature_hex: str) -> bool:
    """Verify an ECDSA secp256k1 DER signature over SHA256(message_bytes).

    Returns True if valid, False otherwise.
    """
    try:
        pub = PublicKey(bytes.fromhex(pubkey_hex))
        sig_bytes = bytes.fromhex(signature_hex)
        digest = hashlib.sha256(message_bytes).digest()
        return pub.verify(sig_bytes, digest, hasher=None)
    except Exception as e:
        logger.warning(f"Signature verification failed: {e}")
        return False


# Singleton
_key_manager: MinerKeyManager | None = None


def get_key_manager() -> MinerKeyManager:
    global _key_manager
    if _key_manager is None:
        _key_manager = MinerKeyManager()
    return _key_manager
