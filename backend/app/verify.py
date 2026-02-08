"""CLI receipt verifier — offline verification of HashPledge preconfirmation receipts.

Usage:
    python -m app.verify --receipt path/to/receipt.json

Verifies:
  1. Commitment hash matches canonical message encoding
  2. secp256k1 ECDSA signature is valid over SHA256(message)
  3. Reports status (does NOT check chain — offline mode)
"""

from __future__ import annotations

import argparse
import json
import sys

from app.preconfirm.crypto import verify_signature
from app.preconfirm.encoding import CommitmentFields


def verify_receipt_file(path: str) -> dict:
    """Verify a receipt JSON file offline."""
    with open(path) as f:
        receipt = json.load(f)

    # Extract message fields
    mf = receipt.get("message_fields", {})
    fields = CommitmentFields(
        miner_id=mf["miner_id"],
        miner_pubkey_hex=mf["miner_pubkey_hex"],
        chain_anchor_bestblockhash=mf["chain_anchor_bestblockhash"],
        chain_anchor_height=mf["chain_anchor_height"],
        txid=mf["txid"],
        valid_from_height=mf["valid_from_height"],
        valid_until_height=mf["valid_until_height"],
        issued_at_unix=mf["issued_at_unix"],
        policy_flags=mf["policy_flags"],
    )

    message_bytes = fields.to_message_bytes()
    computed_hash = fields.commitment_hash()
    stored_hash = receipt.get("commitment_hash", "")

    # Check hash
    hash_valid = computed_hash == stored_hash

    # Check signature
    sig_valid = verify_signature(
        pubkey_hex=mf["miner_pubkey_hex"],
        message_bytes=message_bytes,
        signature_hex=receipt.get("signature", ""),
    )

    # Determine status
    status = receipt.get("status", "UNKNOWN")
    if not hash_valid:
        verification = "INVALID"
        reason = "Commitment hash mismatch"
    elif not sig_valid:
        verification = "INVALID"
        reason = "Signature verification failed"
    elif status == "FULFILLED":
        verification = "FULFILLED"
        reason = "Receipt fulfilled — tx included in validity window"
    elif status == "VIOLATED":
        proofs = receipt.get("proofs", {})
        verification = "VIOLATED"
        reason = proofs.get("violation_reason", "Miner violated commitment")
    else:
        verification = "VALID"
        reason = "Signature and hash valid; chain state not checked (offline)"

    return {
        "verification": verification,
        "commitment_hash_valid": hash_valid,
        "signature_valid": sig_valid,
        "stored_status": status,
        "reason": reason,
        "canonical_message": fields.to_message_string(),
        "computed_hash": computed_hash,
    }


def main():
    parser = argparse.ArgumentParser(
        description="HashPledge receipt verifier (offline)"
    )
    parser.add_argument(
        "--receipt", required=True, help="Path to receipt JSON file"
    )
    args = parser.parse_args()

    result = verify_receipt_file(args.receipt)

    print()
    print("=" * 60)
    print("  HashPledge Receipt Verification")
    print("=" * 60)
    print(f"  Status:          {result['verification']}")
    print(f"  Hash valid:      {result['commitment_hash_valid']}")
    print(f"  Signature valid: {result['signature_valid']}")
    print(f"  Stored status:   {result['stored_status']}")
    print(f"  Reason:          {result['reason']}")
    print()
    print("  Canonical message:")
    for line in result["canonical_message"].split("\n"):
        print(f"    {line}")
    print()
    print(f"  Computed hash:   {result['computed_hash']}")
    print("=" * 60)

    sys.exit(0 if result["verification"] != "INVALID" else 1)


if __name__ == "__main__":
    main()
