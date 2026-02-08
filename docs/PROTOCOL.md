# HashPledge Protocol Specification

## Overview

HashPledge is an application-layer protocol for **preconfirmation receipts** on Bitcoin. It enables a miner (or block builder) to issue a cryptographically signed commitment to include a specific transaction within a defined block-height window, anchored to an observed chain state.

This is **not** a consensus change. It is a voluntary, off-chain commitment mechanism with economic bonding to model credibility.

## What Are Preconfirmations?

A **preconfirmation** is a signed promise by a miner that they will include a specific transaction in one of the next N blocks. Before Bitcoin transactions are mined, users face uncertainty about:

1. **Will my transaction be included?**
2. **When will it be included?**
3. **Can anyone prove a miner promised inclusion and failed?**

HashPledge addresses these questions by producing **verifiable receipts** that:
- Commit to a specific transaction (by txid)
- Bind to a specific chain state (by bestblockhash + height)
- Define a validity window (height range)
- Are cryptographically signed with secp256k1
- Can be independently verified by anyone

## Receipt Format

### Domain Separation

All commitments use the domain separator: `HASHPLEDGE_PRECONF_V1`

This prevents cross-protocol signature reuse attacks.

### Canonical Message Encoding

The message is a deterministic, newline-separated byte string. **JSON is deliberately avoided** due to key ordering ambiguities, whitespace variation, and encoding inconsistencies across implementations.

```
HASHPLEDGE_PRECONF_V1
{miner_id}
{miner_pubkey_hex}           (33 bytes, compressed, hex)
{chain_anchor_bestblockhash} (64 hex chars)
{chain_anchor_height}        (decimal integer ASCII)
{txid}                       (64 hex chars)
{valid_from_height}          (decimal integer ASCII)
{valid_until_height}         (decimal integer ASCII)
{issued_at_unix}             (decimal integer ASCII, seconds)
{policy_flags}               (comma-separated, sorted)
```

No trailing newline. All integers are base-10 ASCII. All hex values are lowercase.

### Commitment Hash

```
commitment_hash = SHA256(message_bytes)    // hex-encoded
```

### Signature

```
digest    = SHA256(message_bytes)          // raw 32 bytes
signature = ECDSA_secp256k1_sign(digest)   // DER-encoded, hex
```

The signature is over the **raw SHA256 digest** (not double-hashed as in Bitcoin transaction signing). This is intentional — the commitment is an application-layer artifact, not a Bitcoin script.

### Verification

To verify a receipt:

1. **Reconstruct** the canonical message from the `message_fields` object
2. **Compute** `SHA256(message_bytes)` and compare to `commitment_hash`
3. **Verify** the ECDSA signature using the miner's compressed public key
4. **Check** chain state: is the txid confirmed within `[valid_from_height, valid_until_height]`?

If the signature is valid but the transaction is not confirmed by `valid_until_height`, the receipt status is **VIOLATED**.

## Policy Flags

| Flag | Meaning |
|------|---------|
| `AUTO_BROADCAST` | Miner committed to broadcast the transaction upon receipt issuance |
| `NO_BROADCAST` | Miner did not commit to broadcasting (user is expected to broadcast) |

Flags are sorted lexicographically and joined with commas. This ensures deterministic encoding.

## Receipt Lifecycle

```
ISSUED → BROADCAST → FULFILLED
                  ↘ VIOLATED
                  ↘ EQUIVOCATED (if double-pledge detected)
```

| Status | Meaning |
|--------|---------|
| `ISSUED` | Receipt signed; TX may not be broadcast yet |
| `BROADCAST` | TX is in the mempool |
| `FULFILLED` | TX confirmed within validity window |
| `VIOLATED` | Validity window expired without confirmation |
| `EQUIVOCATED` | Miner issued conflicting receipts (UTXO overlap detected) |
| `ANCHOR_REORGED` | Anchor block no longer in active chain (receipt invalidated) |
| `CONFIRMED_IN_ANCHOR` | TX confirmed in block at anchor height |

## Equivocation Detection (MILESTONE 1)

### Problem

A dishonest miner could issue multiple receipts that cannot all be satisfied, effectively double-pledging their bond. For example:
- Issue receipt R1 for transaction T1 (spending UTXO A)
- Issue receipt R2 for transaction T2 (also spending UTXO A)
- At most one receipt can be fulfilled (double-spend impossible)
- Miner collects fees from both users but only pays one bond penalty

### UTXO Fingerprint

To detect such conflicts, HashPledge computes a **UTXO fingerprint** for each transaction:

```
1. Decode raw transaction via RPC
2. Extract all input outpoints as "<txid>:<vout>"
3. Sort lexicographically
4. Join with comma  
5. SHA256 hash → utxo_fingerprint (64-char hex)
```

**Example**:
```
inputs: ["abc123:0", "def456:1"]
sorted: ["abc123:0", "def456:1"]
joined: "abc123:0,def456:1"
fingerprint: SHA256("abc123:0,def456:1")
```

### Conflict Detection

When issuing a new receipt:

1. Compute `utxo_fingerprint` from transaction
2. Query all active receipts (ISSUED or BROADCAST) from same miner
3. Check if any receipt has overlapping input outpoints
4. If overlap detected → mark BOTH receipts as `EQUIVOCATED`

### Slashing Rules

| Violation Type | Penalty | Reputation Impact |
|----------------|---------|-------------------|
| Non-inclusion (VIOLATED) | Bond slashed (1× base) | -0.05 |
| Equivocation (EQUIVOCATED) | Bond slashed (1× base per receipt) + reputation | -0.1 |

Equivocation is considered a **more severe** violation because it demonstrates attempted fraud rather than mere failure to deliver.

### Receipt Fields

Equivocated receipts include:

- `utxo_fingerprint`: SHA256 hash of sorted input outpoints
- `status_reason`: Human-readable explanation (e.g., "Equivocation: conflicts with 1 receipt")
- `conflict_receipt_ids`: JSON array of conflicting receipt IDs

### Economic Bonding

Each receipt issuance reserves a bond from the miner's local ledger:

- **RESERVE**: Bond locked at issuance (default: 10,000 sats)
- **RELEASE**: Bond returned on FULFILLED
- **SLASH**: Bond burned on VIOLATED

This is a **local simulation** — no on-chain enforcement. In production, this would map to:
- Lightning channel penalties
- Fidelity bonds (BIP-301 style)
- Reputation systems

## Chain Anchoring & Reorg Detection (MILESTONE 2)

Every receipt includes `chain_anchor_bestblockhash` and `chain_anchor_height`. This serves two purposes:

1. **Context binding**: The receipt claims validity relative to a specific chain tip, not in the abstract.
2. **Reorg detection**: If the anchoring block is no longer in the best chain, the receipt's claims are invalidated.

### Anchor Validation Process

When refreshing a receipt to check status:

1. **Fetch anchor block hash**: Call `getblockhash(anchor_height)` via RPC
2. **Compare hashes**: If `active_hash != anchor_bestblockhash` → **reorg detected**
3. **Mark receipt**: Set status to `ANCHOR_REORGED`
4. **Neutralize bond**: Release bond **without slashing** (miner not at fault)

### Why Bond Neutralization?

A chain reorganization invalidates the receipt's anchoring assumptions, but **this is not the miner's fault**. The miner signed a commitment relative to what was, at the time, the best known chain tip. If that chain tip is later orphaned:

- The receipt cannot be verified against the new chain history
- The miner should not be penalized for factors outside their control
- The bond is **released** (returned to available capacity), not **slashed**

This is encoded as a `BOND_NEUTRALIZED` ledger event with:
- `event_type`: `ANCHOR_NEUTRALIZED`
- `evidence`: JSON containing original anchor hash and new active hash

### Receipt Proof Data

Receipts marked as `ANCHOR_REORGED` include reorg evidence:

```json
{
  "status": "ANCHOR_REORGED",
  "proofs": {
    "reorg_detected": true,
    "anchor_height": 105,
    "anchor_bestblockhash": "abc123...",
    "active_hash_at_anchor": "def456...",
    "checked_at": 1609459200
  },
  "economic": {
    "bond_reserved": 10000,
    "bond_released": 10000,
    "bond_slashed": 0
  }
}
```

### Verification Status with Reorg

The `verification` object includes:

- `verified`: `false` (receipt cannot be verified on active chain)
- `status`: `INVALID_ON_THIS_TIP`
- `reason`: "Anchor block reorged out of active chain"

This allows external verifiers to distinguish between:
- **VIOLATED**: Miner failed to include TX (bond slashed)
- **ANCHOR_REORGED**: Chain reorganized (bond neutralized, no fault)

## Bond Capacity & Resource Limits (MILESTONE 3)

### Problem

In a production preconfirmation system, miners have **finite bonding capacity**. A miner with 100,000 sats in a Lightning channel (or fidelity bond) can only issue receipts totaling up to that amount before exhausting their capacity.

Without capacity tracking, a miner could:
- Issue unlimited receipts up front (violate resource conservation)
- Accept more commitments than they can economically back
- Create systemic fragility

### Capacity Model

Each miner has:

```
bond_capacity_sats    : Maximum bonding capacity (e.g., 100,000 sats)
reserved_bond         : Sum of bonds for active receipts
slashed_bond          : Cumulative bond penalties from violations
available_bond        : capacity - reserved - slashed
```

### Refusal Mechanism

When issuing a new receipt:

1. **Check available capacity**: `available = capacity - reserved - slashed`
2. **If available < required_bond** → **REFUSE** issuance with HTTP 409
3. **Return structured error**:

```json
{
  "detail": {
    "code": "INSUFFICIENT_BOND",
    "message": "Miner does not have sufficient available bond capacity",
    "miner_id": "miner-1",
    "required": 10000,
    "available": 5000
  }
}
```

This is **machine-readable** and allows clients to:
- Detect capacity exhaustion programmatically
- Retry with a lower bond amount (if supported)
- Route to a different miner

### Ledger Events

Refusals are logged as `ISSUANCE_REFUSED` events:

```json
{
  "miner_id": "miner-1",
  "event_type": "ISSUANCE_REFUSED",
  "amount_sats": -10000,
  "balance_after_sats": 5000,
  "evidence": {
    "reason": "INSUFFICIENT_BOND",
    "required": 10000,
    "available": 5000
  }
}
```

### Topup Endpoint (Demo Only)

For testing purposes, capacity can be increased via:

```
POST /api/miners/{miner_id}/topup
{
  "amount_sats": 50000
}
```

This is **feature-flagged** (`enable_demo_topup`) and would not exist in production. In a real system, capacity is backed by on-chain funds or Lightning channels.

### Why HTTP 409 Conflict?

The HTTP status code 409 indicates:
- The request is well-formed and understood
- But cannot be processed due to a **resource conflict** (capacity exhaustion)
- This is distinct from 400 (bad request) or 500 (server error)

### Capacity Arithmetic

Example flow:

| Event | Reserved | Slashed | Available |
|-------|----------|---------|-----------|
| Initial | 0 | 0 | 100,000 |
| Issue receipt R1 (10k) | 10,000 | 0 | 90,000 |
| R1 FULFILLED | 0 | 0 | 100,000 |
| Issue R2 (10k) | 10,000 | 0 | 90,000 |
| R2 VIOLATED | 0 | 10,000 | 90,000 |
| Issue 9 more (10k each) | 90,000 | 10,000 | 0 |
| Attempt 11th issuance | → **HTTP 409 REFUSED** |

## What HashPledge Guarantees

- Cryptographic proof that a specific entity committed to including a specific transaction
- Verifiable detection of commitment violations
- Deterministic, reproducible message encoding
- Economic consequence simulation for violations

## What HashPledge Does NOT Guarantee

- Consensus enforcement — miners can still violate commitments
- Protection against chain reorgs deeper than the anchoring point
- Privacy — receipts are plaintext
- MEV protection — this protocol does not address transaction ordering
