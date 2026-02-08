"""UTXO fingerprint computation for equivocation detection."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from app.bitcoin.rpc import get_rpc
from app.core.logging import get_logger

logger = get_logger("preconfirm.utxo")


def compute_utxo_fingerprint(tx_hex: str) -> str:
    """
    Compute deterministic UTXO fingerprint from transaction hex.
    
    Procedure:
    1. Decode raw transaction via RPC
    2. Extract all input outpoints as "<txid>:<vout>"
    3. Sort lexicographically
    4. Join with ","
    5. SHA256 hash of the resulting string
    
    Args:
        tx_hex: Raw transaction hex string
        
    Returns:
        64-character hex string (SHA256 hash of sorted input outpoints)
    """
    rpc = get_rpc()
    
    try:
        # Decode transaction
        decoded = rpc.call("decoderawtransaction", [tx_hex])
        
        # Extract input outpoints
        inputs = decoded.get("vin", [])
        outpoints = []
        
        for inp in inputs:
            # Skip coinbase transactions (they have no txid)
            if "txid" in inp and "vout" in inp:
                outpoint = f"{inp['txid']}:{inp['vout']}"
                outpoints.append(outpoint)
        
        if not outpoints:
            # No inputs (coinbase) - use txid as fingerprint
            txid = decoded.get("txid", "")
            return hashlib.sha256(txid.encode()).hexdigest()
        
        # Sort lexicographically for determinism
        outpoints.sort()
        
        # Join with comma
        fingerprint_str = ",".join(outpoints)
        
        # SHA256 hash
        fingerprint = hashlib.sha256(fingerprint_str.encode()).hexdigest()
        
        logger.debug(f"UTXO fingerprint computed: {fingerprint} from {len(outpoints)} inputs")
        
        return fingerprint
        
    except Exception as e:
        logger.error(f"Failed to compute UTXO fingerprint: {e}")
        raise ValueError(f"Failed to decode transaction: {e}")


def extract_input_outpoints(tx_hex: str) -> list[str]:
    """
    Extract input outpoints from transaction hex as list of "txid:vout" strings.
    
    Args:
        tx_hex: Raw transaction hex string
        
    Returns:
        List of outpoint strings in format "txid:vout"
    """
    rpc = get_rpc()
    
    try:
        decoded = rpc.call("decoderawtransaction", [tx_hex])
        inputs = decoded.get("vin", [])
        outpoints = []
        
        for inp in inputs:
            if "txid" in inp and "vout" in inp:
                outpoint = f"{inp['txid']}:{inp['vout']}"
                outpoints.append(outpoint)
        
        return outpoints
        
    except Exception as e:
        logger.error(f"Failed to extract outpoints: {e}")
        raise ValueError(f"Failed to decode transaction: {e}")


def check_fingerprint_overlap(fp1: str, tx_hex1: str, fp2: str, tx_hex2: str) -> bool:
    """
    Check if two UTXO fingerprints represent overlapping input sets.
    
    Two receipts equivocate if they share at least one input outpoint,
    as this means both cannot be included (double-spend attempt).
    
    Args:
        fp1: First UTXO fingerprint
        tx_hex1: First transaction hex
        fp2: Second UTXO fingerprint  
        tx_hex2: Second transaction hex
        
    Returns:
        True if fingerprints overlap (share at least one input), False otherwise
    """
    # Quick shortcut: if fingerprints are identical, definite overlap
    if fp1 == fp2:
        return True
    
    # Extract actual outpoints and check for intersection
    try:
        outpoints1 = set(extract_input_outpoints(tx_hex1))
        outpoints2 = set(extract_input_outpoints(tx_hex2))
        
        overlap = bool(outpoints1 & outpoints2)
        
        if overlap:
            shared = outpoints1 & outpoints2
            logger.info(f"UTXO overlap detected: {len(shared)} shared inputs")
        
        return overlap
        
    except Exception as e:
        logger.warning(f"Could not check fingerprint overlap: {e}")
        # Fall back to fingerprint equality
        return fp1 == fp2
