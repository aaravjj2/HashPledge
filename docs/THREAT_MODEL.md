# HashPledge Threat Model

## Trust Assumptions

| Entity | Trust Level | Notes |
|--------|-------------|-------|
| Bitcoin Core (regtest) | Trusted | Assumed correct consensus implementation |
| Miner service | Semi-trusted | Has economic incentive (bond) to behave; can equivocate |
| User | Untrusted | May submit invalid intents; verification is independent |
| Network | Untrusted | Assumes adversarial network conditions |

## Threat Analysis

### 1. Miner Equivocation (Non-Inclusion)

**Threat**: A miner issues a preconfirmation receipt but does not include the transaction.

**Detection**: The verification endpoint checks if the txid is confirmed within the validity window. If `current_height > valid_until_height` and the tx is unconfirmed, the receipt is marked `VIOLATED`.

**Consequence**: Bond is slashed in the local ledger. In production, this would trigger:
- Reputation penalty
- Fidelity bond forfeiture
- Removal from preconfirmation provider list

**Residual risk**: Miner may still profit if the benefit of equivocation exceeds the slashed bond. Bond sizing is critical.

### 1a. Miner Equivocation (Double-Pledge) — MILESTONE 1

**Threat**: A dishonest miner issues multiple receipts that cannot all be satisfied (overlapping UTXO sets).

**Example**:
1. User A requests preconfirmation for TX1 (spending UTXO X)
2. User B requests preconfirmation for TX2 (also spending UTXO X)
3. Miner issues receipts for both
4. Only one can be fulfilled (double-spend impossible)
5. Miner collects fees/bonds from both users but only pays one penalty

**Detection**: 
- Compute **UTXO fingerprint** (SHA256 of sorted input outpoints) for each transaction
- On receipt issuance, check if any active receipts from same miner share input outpoints
- If overlap detected → mark BOTH receipts as `EQUIVOCATED` immediately

**Consequence**: 
- Both conflicting receipts marked `EQUIVOCATED`
- Bond slashed for each equivocated receipt
- Miner reputation decreased by larger penalty (-0.1 vs -0.05 for simple violation)
- Future issuance capacity may be restricted based on reputation

**Mitigation**:
- UTXO fingerprinting provides deterministic conflict detection
- Slashing both receipts ensures miner cannot profit from equivocation
- Public conflict evidence (`conflict_receipt_ids`) enables proof of fraud

**Residual risk**: Miner could collude with users to split bond penalties, but loses reputation which affects future earning capacity.

### 2. Miner Censorship

**Threat**: Miner intentionally excludes a transaction despite having committed to it.

**Outcome**: Same as equivocation — detected via chain state, bond slashed.

**Limitation**: HashPledge cannot force inclusion. It can only detect and economically penalize non-inclusion.

### 3. Chain Reorganization — MILESTONE 2

**Threat**: A reorg removes or orphans the block at the receipt's anchor height, invalidating the receipt's chain context.

**Example**:
1. Miner issues receipt with anchor at height 105, hash `abc123`
2. Another miner produces a longer chain, orphaning block 105
3. The anchor block `abc123` is no longer in the active chain
4. Receipt's verification context is invalidated

**Detection** (MILESTONE 2 implementation):
- On receipt refresh, call `getblockhash(anchor_height)` via RPC
- Compare returned hash with `chain_anchor_bestblockhash` from receipt
- If hashes don't match → reorg detected
- Mark receipt status as `ANCHOR_REORGED`

**Consequence**: 
- Receipt status: `ANCHOR_REORGED`
- Verification status: `INVALID_ON_THIS_TIP` (receipt cannot be verified on current chain)
- Bond outcome: **Neutralized** (released, not slashed)
- Ledger event: `ANCHOR_NEUTRALIZED` with reorg evidence

**Key Design Decision — Why Not Slash?**:

The miner signed a commitment relative to what was, at the time, the best known chain tip. If that chain tip is later orphaned, **this is not the miner's fault**. The miner:
- Did not control the reorg
- Made a commitment in good faith
- Cannot retroactively change history

Therefore, the bond is **released** (returned to available capacity) rather than **slashed**. This differentiates between:
- **VIOLATED**: Miner failed to include TX (miner fault → slash)
- **ANCHOR_REORGED**: Chain reorganized (network fault → neutralize)

**Proof Data**:

Receipts marked `ANCHOR_REORGED` include reorg evidence:
```json
{
  "reorg_detected": true,
  "anchor_height": 105,
  "anchor_bestblockhash": "abc123...",
  "active_hash_at_anchor": "def456...",
  "checked_at": 1609459200
}
```

This enables offline verifiers to independently confirm the reorg occurred.

**Residual Risk**: 
- Deep reorgs (6+ blocks) are rare but possible
- Receipts with anchors in reorged chains are invalidated but bonds are safe
- Users may need to re-request preconfirmation on the new chain tip

### 4. Double-Spend Attack

**Threat**: User creates two conflicting transactions (same UTXOs) and requests preconfirmation for both.

**Detection**: Bitcoin Core will reject the second `sendrawtransaction` (double-spend). Only one can be valid.

**Limitation**: If the user broadcasts the conflicting transaction through a different node, the miner may not see the conflict until block inclusion. This is a fundamental Bitcoin mempool limitation.

### 5. Signature Forgery

**Threat**: Attacker forges a receipt signature to falsely claim a miner committed to inclusion.

**Protection**: secp256k1 ECDSA is assumed computationally infeasible to forge. The miner's compressed public key is published and verifiable.

### 6. Replay Attacks

**Threat**: Reuse a valid receipt in a different context (different chain, different height).

**Protection**: The canonical message includes:
- `chain_anchor_bestblockhash` (binds to specific chain state)
- `chain_anchor_height` (binds to specific height)
- `issued_at_unix` (binds to time)
- Domain separator `HASHPLEDGE_PRECONF_V1` (prevents cross-protocol reuse)

### 7. Key Compromise

**Threat**: Miner's signing key is leaked.

**Consequence**: Attacker can forge receipts that appear to come from the miner.

**Mitigation**: 
- Keys are stored with restricted file permissions (0600)
- Keys are on a mounted volume, not committed to code
- In production: HSM, key rotation, multi-sig

### 8. Sybil Miners

**Threat**: Attacker creates many miner identities with small bonds to issue fraudulent receipts.

**Limitation**: The current demo uses a flat bond per miner. In production, bond requirements should scale with the volume of preconfirmations issued.

### 9. Bond Capacity Exhaustion Attack — MILESTONE 3

**Threat**: An attacker floods a miner with preconfirmation requests to exhaust bonding capacity, denying service to legitimate users.

**Example**:
1. Miner has 100,000 sats capacity, with 80,000 sats available
2. Attacker issues 8 receipts (10k each), locking all available capacity
3. Legitimate user requests preconfirmation → **refused** (HTTP 409)
4. Miner cannot serve legitimate traffic until bonds are released (TX confirmed or violated)

**Detection** (MILESTONE 3 implementation):
- Track bonding capacity: `available = capacity - reserved - slashed`
- On receipt issuance, check if `available >= required_bond`
- If insufficient → return HTTP 409 with machine-readable error:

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

**Mitigation**:
- **Finite capacity**: Explicitly model bond limits (no unbounded issuance)
- **Graceful refusal**: HTTP 409 with structured error (not 500 crash)
- **Capacity routing**: Clients can detect exhaustion and try alternate miners
- **Fee prioritization**: In production, higher-fee requests could evict lower-fee ones
- **Reputation system**: Low-reputation users may have lower priority

**Consequence**:
- Refusal logged as `ISSUANCE_REFUSED` ledger event
- No bond reserved (request rejected before commitment)
- Miner reputation unaffected (refusal is not a violation)

**Production Considerations**:
- **Dynamic pricing**: Bond cost increases as capacity fills
- **Reserve allocation**: VIP users get guaranteed capacity quotas
- **Temporal limits**: Maximum receipts per time window (rate limiting)
- **Collateral scaling**: Bond requirement scales with TX size/value

**Residual Risk**: 
- Attacker with large funds can still exhaust capacity by issuing many legitimate-looking receipts
- Defense requires fee market + reputation system + rate limiting
- Single miner = single point of failure (production needs miner marketplace)

## Security Properties

| Property | Guaranteed? | Notes |
|----------|-------------|-------|
| Commitment authenticity | Yes | secp256k1 ECDSA |
| Commitment non-repudiation | Yes | Signed receipt is publicly verifiable |
| Inclusion | No | Voluntary; economic incentive only |
| Atomicity | No | Receipt issuance and tx broadcast are separate |
| Reorg safety | Partial | Anchored to chain tip; deep reorgs invalidate |
| Privacy | No | All receipt fields are plaintext |

## Limitations of the Demo

1. **Local ledger only**: Bond accounting is simulated in SQLite. No on-chain enforcement.
2. **Single miner**: Demo runs one miner identity. Production would have a marketplace.
3. **Regtest only**: Uses Bitcoin Core regtest mode with manual mining (not mainnet).
4. **No MEV protection**: Transaction ordering within blocks is not addressed.
5. **No fee market integration**: The commitment doesn't account for fee competition.
6. **Topup endpoint**: Demo includes a capacity topup endpoint (feature-flagged) that wouldn't exist in production — real capacity is backed by Lightning channels or fidelity bonds.
