"""Canonical message encoding for preconfirmation receipts.

The message format uses deterministic newline-separated fields with an
explicit domain separation prefix. This avoids JSON canonicalization
ambiguities and provides a stable, auditable byte representation.

Format:
    HASHPLEDGE_PRECONF_V1\n
    {miner_id}\n
    {miner_pubkey_hex}\n
    {chain_anchor_bestblockhash}\n
    {chain_anchor_height}\n
    {txid}\n
    {valid_from_height}\n
    {valid_until_height}\n
    {issued_at_unix}\n
    {policy_flags}

All integer fields are decimal ASCII. No trailing newline.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

DOMAIN_SEPARATOR = "HASHPLEDGE_PRECONF_V1"


@dataclass(frozen=True)
class CommitmentFields:
    """Typed container for all fields in a preconfirmation commitment."""

    miner_id: str
    miner_pubkey_hex: str
    chain_anchor_bestblockhash: str
    chain_anchor_height: int
    txid: str
    valid_from_height: int
    valid_until_height: int
    issued_at_unix: int
    policy_flags: str  # comma-separated, stable order

    def to_message_bytes(self) -> bytes:
        """Encode fields into the canonical byte representation."""
        parts = [
            DOMAIN_SEPARATOR,
            self.miner_id,
            self.miner_pubkey_hex,
            self.chain_anchor_bestblockhash,
            str(self.chain_anchor_height),
            self.txid,
            str(self.valid_from_height),
            str(self.valid_until_height),
            str(self.issued_at_unix),
            self.policy_flags,
        ]
        return "\n".join(parts).encode("utf-8")

    def to_message_string(self) -> str:
        """Return the canonical message as a string (for display/audit)."""
        return self.to_message_bytes().decode("utf-8")

    def commitment_hash(self) -> str:
        """SHA256 hash of the canonical message bytes, hex-encoded."""
        return hashlib.sha256(self.to_message_bytes()).hexdigest()

    def to_dict(self) -> dict:
        """Serialize fields for JSON representation."""
        return {
            "domain": DOMAIN_SEPARATOR,
            "miner_id": self.miner_id,
            "miner_pubkey_hex": self.miner_pubkey_hex,
            "chain_anchor_bestblockhash": self.chain_anchor_bestblockhash,
            "chain_anchor_height": self.chain_anchor_height,
            "txid": self.txid,
            "valid_from_height": self.valid_from_height,
            "valid_until_height": self.valid_until_height,
            "issued_at_unix": self.issued_at_unix,
            "policy_flags": self.policy_flags,
        }


def compute_policy_flags(auto_broadcast: bool, simulate_noncompliance: bool) -> str:
    """Compute deterministic policy flags string."""
    flags: list[str] = []
    if auto_broadcast and not simulate_noncompliance:
        flags.append("AUTO_BROADCAST")
    else:
        flags.append("NO_BROADCAST")
    return ",".join(sorted(flags))
