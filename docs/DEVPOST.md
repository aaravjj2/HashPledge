# HashPledge — DevPost Submission

## Inspiration

Bitcoin transactions sit in a mempool with no guarantees. Users have no way to know if a miner will include their transaction, when it will be included, or to prove a miner broke a promise. Ethereum's ecosystem has explored preconfirmations and proposer commitments, but Bitcoin lacks equivalent tooling. We asked: **what would verifiable miner commitments look like on Bitcoin, using only application-layer cryptography?**

## What It Does

HashPledge provides **preconfirmation receipts** — cryptographically signed miner commitments to include a specific Bitcoin transaction within a defined block-height window. Every receipt is:

- **Anchored** to a specific chain tip (`bestblockhash`) for context
- **Signed** with secp256k1 ECDSA for authenticity
- **Verifiable** by anyone who has the receipt JSON
- **Economically bonded** — miners lock collateral that is slashed on violation
- **Equivocation-resistant** — detects miners issuing conflicting receipts via UTXO fingerprinting

The system demonstrates three paths:
- **Success**: Receipt issued → TX broadcast and mined → receipt verifies as FULFILLED → bond released
- **Failure**: Receipt issued → TX not broadcast (simulated noncompliance) → blocks mined past expiry → receipt verifies as VIOLATED → bond slashed
- **Equivocation**: Miner issues two receipts with overlapping UTXOs → both marked EQUIVOCATED → bonds slashed → reputation decreased

## How We Built It

### Architecture
- **Bitcoin Core (regtest)** — real Bitcoin node for transaction creation, signing, broadcasting, and mining
- **FastAPI backend** — Python 3.11 service handling all protocol logic
- **React + TypeScript frontend** — interactive UI with one-click demo scenarios
- **Docker Compose** — single-command deployment

### Cryptographic Design
- **Domain-separated messages**: `HASHPLEDGE_PRECONF_V1\n{fields}` prevents cross-protocol signature reuse
- **Deterministic encoding**: Newline-separated ASCII fields (no JSON canonicalization ambiguity)
- **secp256k1 ECDSA**: Same curve as Bitcoin, using libsecp256k1 via `coincurve`
- **SHA256 commitment hash**: Standard Bitcoin-aligned hash function

### Key Innovation
Unlike simple signed timestamps, HashPledge receipts:
1. Bind to **observed chain state** (bestblockhash), making them contextual to the miner's view
2. Define explicit **validity windows** by block height
3. Include **policy flags** documenting miner obligations
4. Implement a **slashing ledger** modeling economic consequences
5. **Detect equivocation** via UTXO fingerprinting — miners cannot double-pledge with overlapping transactions

## Challenges We Ran Into

- **Canonical encoding**: JSON canonicalization is subtly broken across languages. We chose explicit newline-delimited ASCII with strict type formatting.
- **Transaction lifecycle**: Bitcoin Core's wallet RPC requires careful orchestration (createrawtx → fundrawtx → signrawtx → sendrawtx), and each step can fail with regtest-specific edge cases.
- **Bond accounting**: Getting the reserve/release/slash lifecycle correct with proper idempotency and edge case handling (e.g., late inclusion vs. no inclusion).

## Accomplishments We're Proud Of

- **Full end-to-end flow** from intent creation through preconfirmation, mining, verification, and slashing — all against a real Bitcoin node
- **Deterministic demo scripts** that produce reproducible results every time
- **CLI receipt verifier** for offline verification — doesn't need a running backend
- **Clean protocol specification** that a Bitcoin protocol engineer could audit

## What We Learned

- Preconfirmation systems require careful domain separation and message encoding
- Economic bonding design is harder than signing — the incentive alignment matters more than the cryptography
- Bitcoin's regtest mode is excellent for protocol prototyping

## What's Next

- **Fidelity bonds on-chain**: Move from local SQLite ledger to Bitcoin script-based bonds
- **Multi-miner marketplace**: Multiple miners competing to offer preconfirmations
- **Lightning integration**: Use payment channels for instant bond settlement
- **Reorg detection**: Monitor for chain reorganizations that invalidate receipt anchors
- **P2P receipt gossip**: Distribute receipts through a gossip network for public accountability

## How to Run

```bash
git clone <repo> && cd hashpledge
make up      # Start everything
make demo    # Run success + failure scenarios
```

That's it. No API keys. No external services. Runs entirely offline.

## Built With

Bitcoin Core, Python, FastAPI, React, TypeScript, secp256k1, Docker, SQLite
