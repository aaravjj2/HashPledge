# HashPledge Architecture

## Component Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                        Docker Compose                           │
│                                                                 │
│  ┌──────────────┐   ┌──────────────────┐   ┌────────────────┐  │
│  │              │   │                  │   │                │  │
│  │  Bitcoin Core │◄──│  FastAPI Backend  │◄──│  React Frontend│  │
│  │  (regtest)   │   │                  │   │  (Vite + TS)   │  │
│  │              │   │  ┌────────────┐  │   │                │  │
│  │  Port 18443  │   │  │ SQLite DB  │  │   │  Port 5173     │  │
│  │  JSON-RPC    │   │  └────────────┘  │   │  (nginx proxy) │  │
│  │              │   │  ┌────────────┐  │   │                │  │
│  │              │   │  │ Miner Keys │  │   │                │  │
│  │              │   │  │ (secp256k1)│  │   │                │  │
│  │              │   │  └────────────┘  │   │                │  │
│  │              │   │  Port 8000       │   │                │  │
│  └──────────────┘   └──────────────────┘   └────────────────┘  │
│                                                                 │
│  Volumes: bitcoin_data, backend_data                            │
└─────────────────────────────────────────────────────────────────┘
```

## Backend Module Structure

```
backend/app/
├── main.py                  # FastAPI app, lifespan, CORS
├── verify.py                # CLI receipt verifier
├── core/
│   ├── config.py            # Settings from env vars
│   └── logging.py           # Structured logging
├── db/
│   ├── models.py            # SQLAlchemy ORM models
│   └── session.py           # Engine, session factory, init
├── bitcoin/
│   ├── rpc.py               # Bitcoin Core JSON-RPC client
│   └── wallet.py            # Wallet management, tx creation
├── preconfirm/
│   ├── encoding.py          # Canonical message builder
│   ├── crypto.py            # secp256k1 sign/verify
│   └── service.py           # Business logic (issue, verify, slash)
└── api/
    ├── routes_chain.py      # /api/chain/*
    ├── routes_intents.py    # /api/intents/*
    ├── routes_preconfirm.py # /api/preconfirm, /api/receipts/*
    ├── routes_verify.py     # /api/verify/*
    └── routes_miners.py     # /api/miners
```

## Database Schema

### `intents`

| Column | Type | Description |
|--------|------|-------------|
| id | VARCHAR(36) PK | UUID |
| recipient_address | VARCHAR(100) | Destination address |
| amount_sats | INTEGER | Amount in satoshis |
| fee_rate_sat_vb | INTEGER | Fee rate |
| tx_hex | TEXT | Signed raw transaction hex |
| txid | VARCHAR(64) | Transaction ID |
| created_height | INTEGER | Chain height at creation |
| anchor_bestblockhash | VARCHAR(64) | Chain tip at creation |
| status | ENUM | CREATED, BROADCAST, CONFIRMED |
| created_at | DATETIME | Timestamp |

### `receipts`

| Column | Type | Description |
|--------|------|-------------|
| id | VARCHAR(36) PK | UUID |
| intent_id | VARCHAR(36) FK | Reference to intent |
| miner_id | VARCHAR(50) | Miner identity |
| miner_pubkey_hex | VARCHAR(66) | Compressed secp256k1 pubkey |
| txid | VARCHAR(64) | Transaction ID |
| commitment_hash | VARCHAR(64) | SHA256 of canonical message |
| signature | TEXT | DER-encoded ECDSA signature |
| chain_anchor_* | Various | Chain state at issuance |
| valid_from_height | INTEGER | Start of validity window |
| valid_until_height | INTEGER | End of validity window |
| issued_at_unix | INTEGER | Unix timestamp |
| policy_flags | VARCHAR(200) | Comma-separated flags |
| status | ENUM | ISSUED, BROADCAST, FULFILLED, VIOLATED |
| included_block_hash | VARCHAR(64) | Block that included the tx |
| included_height | INTEGER | Height of inclusion |
| violation_* | Various | Violation details |
| bond_reserved | INTEGER | Bond locked (sats) |
| bond_released | INTEGER | Bond returned (sats) |
| bond_slashed | INTEGER | Bond burned (sats) |

### `miner_ledger`

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER PK | Auto-increment |
| miner_id | VARCHAR(50) | Miner identity |
| pubkey_hex | VARCHAR(66) | Public key |
| total_bond | INTEGER | Total bond balance |
| reserved_bond | INTEGER | Currently locked |
| slashed_bond | INTEGER | Permanently burned |
| receipts_issued | INTEGER | Count |
| receipts_fulfilled | INTEGER | Count |
| receipts_violated | INTEGER | Count |

### `ledger_events`

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER PK | Auto-increment |
| miner_id | VARCHAR(50) | Miner |
| receipt_id | VARCHAR(36) | Related receipt |
| event_type | VARCHAR(20) | RESERVE, RELEASE, SLASH |
| amount | INTEGER | Sats |
| balance_after | INTEGER | Remaining available |
| reason | VARCHAR(200) | Human-readable |
| created_at | DATETIME | Timestamp |

## API Summary

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/chain/status` | Chain height, bestblockhash, balance |
| POST | `/api/chain/mine` | Mine N blocks |
| POST | `/api/intents` | Create transaction intent |
| GET | `/api/intents` | List all intents |
| GET | `/api/intents/{id}` | Get intent by ID |
| POST | `/api/preconfirm` | Issue preconfirmation receipt |
| GET | `/api/receipts` | List all receipts |
| GET | `/api/receipts/{id}` | Get receipt by ID |
| POST | `/api/receipts/{id}/refresh` | Re-check chain state |
| GET | `/api/verify/receipt/{id}` | Full cryptographic verification |
| GET | `/api/miners` | List miners and bond status |
| GET | `/health` | Health check |

## Data Flow

### Success Path
```
User                    Backend                 Bitcoin Core
  │                        │                        │
  ├─ POST /intents ───────►│                        │
  │                        ├─ createrawtx ─────────►│
  │                        ├─ fundrawtx ───────────►│
  │                        ├─ signrawtx ───────────►│
  │◄── intent (txid) ──────┤                        │
  │                        │                        │
  ├─ POST /preconfirm ────►│                        │
  │                        ├─ sign(secp256k1) ──── local
  │                        ├─ sendrawtx ───────────►│
  │                        ├─ reserve bond ──────── DB
  │◄── receipt ────────────┤                        │
  │                        │                        │
  ├─ POST /chain/mine ────►│                        │
  │                        ├─ generatetoaddress ───►│
  │◄── mined ──────────────┤                        │
  │                        │                        │
  ├─ GET /verify ─────────►│                        │
  │                        ├─ verify sig ────────── local
  │                        ├─ getrawtx ────────────►│
  │                        ├─ release bond ──────── DB
  │◄── FULFILLED ──────────┤                        │
```

### Failure Path
```
  ├─ POST /preconfirm ────►│ (simulate_noncompliance=true)
  │                        ├─ sign(secp256k1) ──── local
  │                        ├─ [NO broadcast] ───── skip
  │                        ├─ reserve bond ──────── DB
  │◄── receipt (ISSUED) ───┤                        │
  │                        │                        │
  ├─ POST /chain/mine(3) ─►│ (past valid_until)    │
  │                        │                        │
  ├─ GET /verify ─────────►│                        │
  │                        ├─ verify sig ────────── local
  │                        ├─ getrawtx → not found ─►│
  │                        ├─ height > valid_until ─ check
  │                        ├─ slash bond ────────── DB
  │◄── VIOLATED ───────────┤                        │
```
