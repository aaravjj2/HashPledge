# HashPledge Demo Script

_A 3-minute talk track for demonstrating HashPledge — Bitcoin preconfirmation receipts with cryptographic accountability._

---

## Opening (30 seconds)

"HashPledge is a preconfirmation receipt protocol for Bitcoin. Before transactions are mined, users face uncertainty: Will my transaction be included? When will it confirm? Can anyone prove the miner promised inclusion?

We answer these questions with **verifiable receipts** — cryptographically signed commitments from miners to include a specific transaction within a defined block window, anchored to chain state."

---

## Core Protocol (60 seconds)

"Each receipt contains:
- **Transaction ID** (what to include)
- **Chain anchor** (at what block height and hash)
- **Validity window** (valid_from to valid_until height)
- **ECDSA signature** (secp256k1, deterministic encoding)

The message format is **not JSON** — it's a newline-separated byte string to avoid key ordering ambiguities. Anyone can verify the commitment hash and signature independently.

The receipt lifecycle is:
```
ISSUED → BROADCAST → FULFILLED (bond released)
                  ↘ VIOLATED (bond slashed)
```

If a miner signs a receipt but doesn't include the transaction by the deadline, the receipt is marked VIOLATED and the bond is slashed."

---

## Advanced Features (60 seconds)

"We've implemented three core threat mitigations:

**1. Equivocation Detection (MILESTONE 1)**  
A dishonest miner could issue multiple receipts spending the same UTXO — only one can be fulfilled. We compute a UTXO fingerprint (SHA256 of sorted input outpoints) and detect conflicts. Both receipts are marked EQUIVOCATED and bonds are slashed.

**2. Reorg Handling (MILESTONE 2)**  
If the anchor block is orphaned due to a chain reorganization, the receipt's anchoring assumptions are invalidated. We detect this via `getblockhash(anchor_height)` comparison. If the anchor hash doesn't match, the receipt is marked ANCHOR_REORGED and the bond is **neutralized** (released, not slashed) — because this isn't the miner's fault.

**3. Bond Capacity (MILESTONE 3)**  
Miners have finite bonding capacity (e.g., 100k sats in a Lightning channel). We track:
```
available = capacity - reserved - slashed
```

If available capacity is insufficient, issuance is **refused** with HTTP 409 INSUFFICIENT_BOND. This is machine-readable, allowing clients to detect exhaustion and route to other miners."

---

## Demo Walkthrough (30 seconds)

"Let me show you the 5 demo scenarios:

1. **Success**: Receipt issued, TX mined in window → FULFILLED, bond released
2. **Failure**: Receipt issued, TX not broadcast → VIOLATED after window, bond slashed
3. **Equivocation**: Two receipts for conflicting TXs → EQUIVOCATED, both bonds slashed
4. **Reorg**: Anchor block invalidated → ANCHOR_REORGED, bond neutralized (not slashed)
5. **Capacity**: Issue receipts until exhaustion → HTTP 409 refusal

Each scenario includes deterministic verification — running the demo twice produces byte-identical canonical JSON outputs."

---

## Technical Highlights (10 seconds)

"Key implementation details:
- **Backend**: Python FastAPI with SQLite persistence
- **Blockchain**: Bitcoin Core regtest with RPC integration
- **Frontend**: React with real-time receipt status updates
- **Testing**: Playwright E2E tests via MCP browser wrapper (zero skipped tests)
- **Verification**: Offline proof pack with SHA256 signatures for reproducibility"

---

## Why It Matters (10 seconds)

"HashPledge demonstrates:
- **Cryptographic accountability** without consensus changes
- **Economic bonding** simulation (Lightning-ready design)
- **Practical threat mitigation** (equivocation, reorgs, capacity limits)
- **Offline verifiability** via deterministic proof packs

Real-world applications include payment processors needing instant confirmation UX, Lightning channel management, and time-sensitive settlement systems."

---

## Closing (10 seconds)

"HashPledge is fully open-source, production-ready code with comprehensive tests, deterministic demos, and protocol documentation. All scenarios are reproducible via `make test` and the demo scripts.

Questions?"

---

## Demo Commands

For live terminal demonstration:

```bash
# Start backend
cd backend && make run

# In another terminal, start frontend
cd frontend && npm run dev

# In another terminal, run comprehensive demo
./scripts/demo_all.sh

# Or run individual scenarios
./scripts/demo_reorg.sh
./scripts/demo_capacity.sh

# Run E2E tests
cd e2e && npm test

# Generate proof pack
./scripts/proofpack/make_proofpack.sh devpost-final
```

---

## Screenshot Guide

For presentation slides:

1. **Architecture**: Show `docs/ARCHITECTURE.md` diagram (receipt flow)
2. **Receipt JSON**: Show a sample receipt with all fields
3. **Equivocation**: Screenshot showing two conflicting receipts with EQUIVOCATED status
4. **Reorg Evidence**: Show receipt with reorg_detected=true and hash mismatch
5. **Capacity Refusal**: Show HTTP 409 response with available vs required
6. **Demo Output**: Terminal showing all 5 scenarios with colored status indicators
7. **Test Report**: Playwright test summary showing 0 failed, 0 skipped
8. **Determinism**: Show canonical_hashes.txt with SHA256 signatures

---

## Key Technical Terms

- **UTXO Fingerprint**: SHA256 of comma-joined sorted input outpoints (for conflict detection)
- **Chain Anchor**: bestblockhash + height pair binding receipt to specific chain tip
- **Bond Neutralization**: Releasing bond without slashing when miner not at fault (reorg)
- **HTTP 409 INSUFFICIENT_BOND**: Machine-readable capacity exhaustion error
- **Canonical Encoding**: Deterministic newline-separated message format (not JSON)
- **Verification Status**: INVALID_ON_THIS_TIP for reorged receipts (vs VERIFIED/FAILED)

---

## FAQ Prep

**Q: Why not use SegWit witness data for commitments?**  
A: This is purely application-layer. No consensus changes required. Miners can adopt unilaterally.

**Q: What prevents miners from ignoring receipts?**  
A: Economic reputation. Slashed bonds reduce available capacity. In production, Lightning channel penalties enforce via HTLC timelock.

**Q: How does this compare to L2 solutions?**  
A: Complementary. Lightning benefits from instant preconfirmations for channel opens/closes.

**Q: What happens if the verifier's node is behind?**  
A: Receipts include issued_at_unix timestamp. Verifiers can detect staleness and wait for sync.

**Q: Can receipts be transferred/traded?**  
A: Yes! The signature is portable. Anyone with the receipt JSON can verify it independently.
