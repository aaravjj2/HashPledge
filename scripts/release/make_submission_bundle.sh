#!/usr/bin/env bash
#
# Create submission bundle for devpost/offline distribution
# Packages the complete project with proof pack for offline verification
#

set -eo pipefail

TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BUNDLE_DIR="artifacts/submission"
BUNDLE_NAME="HashPledge_submission_${TIMESTAMP}.zip"
TEMP_ROOT="$BUNDLE_DIR/temp_bundle"

echo "======================================"
echo "  HASHPLEDGE SUBMISSION BUNDLER"
echo "======================================"
echo ""
echo "Timestamp: $TIMESTAMP"
echo "Output: $BUNDLE_DIR/$BUNDLE_NAME"
echo ""

# Create bundle directory
mkdir -p "$BUNDLE_DIR"
rm -rf "$TEMP_ROOT"
mkdir -p "$TEMP_ROOT/HashPledge"

# Copy source code (exclude node_modules, .venv, etc.)
echo "[1/6] Copying source code..."
rsync -a \
  --exclude='.git' \
  --exclude='node_modules' \
  --exclude='.venv' \
  --exclude='__pycache__' \
  --exclude='*.pyc' \
  --exclude='dist' \
  --exclude='build' \
  --exclude='.mypy_cache' \
  --exclude='.pytest_cache' \
  --exclude='.ruff_cache' \
  --exclude='artifacts/bitcoin_data' \
  --exclude='artifacts/submission' \
  . "$TEMP_ROOT/HashPledge/"

echo "  ✓ Source code copied"

# Copy latest proof pack for devpost-final
echo "[2/6] Including latest proof pack..."
LATEST_PROOFPACK=$(ls -td artifacts/proof/*devpost-final* 2>/dev/null | head -1)

if [ -n "$LATEST_PROOFPACK" ] && [ -d "$LATEST_PROOFPACK" ]; then
  PACK_NAME=$(basename "$LATEST_PROOFPACK")
  cp -r "$LATEST_PROOFPACK" "$TEMP_ROOT/HashPledge/artifacts/proof/$PACK_NAME"
  echo "  ✓ Proof pack included: $PACK_NAME"
else
  echo "  ⚠ No devpost-final proof pack found, run: make proof MILESTONE=devpost-final"
fi

# Copy key documentation
echo "[3/6] Copying documentation..."
mkdir -p "$TEMP_ROOT/HashPledge/docs"
for doc in DEVPOST.md PROTOCOL.md THREAT_MODEL.md DEMO_SCRIPT.md ARCHITECTURE.md; do
  if [ -f "docs/$doc" ]; then
    cp "docs/$doc" "$TEMP_ROOT/HashPledge/docs/"
    echo "  ✓ $doc"
  fi
done

# Copy demo outputs
echo "[4/6] Copying demo outputs..."
if [ -d "artifacts/demo_outputs" ]; then
  cp -r artifacts/demo_outputs "$TEMP_ROOT/HashPledge/artifacts/"
  echo "  ✓ Demo outputs copied"
  
  if [ -f "artifacts/demo_outputs/canonical_hashes.txt" ]; then
    echo "    SHA256 signatures: $(wc -l < artifacts/demo_outputs/canonical_hashes.txt) files"
  fi
fi

# Create offline-readable README
echo "[5/6] Creating submission README..."
cat > "$TEMP_ROOT/HashPledge/SUBMISSION_README.md" <<'EOF'
# HashPledge Submission Bundle

This is an **offline-verifiable submission package** for HashPledge, containing:

1. **Complete source code** (backend + frontend + tests)
2. **Latest proof pack** (test results, screenshots, enforcement logs)
3. **Demo outputs** (canonical JSON + deterministic hashes)
4. **Documentation** (DEVPOST.md, PROTOCOL.md, THREAT_MODEL.md, DEMO_SCRIPT.md)

## Quick Start (Offline Verification)

### 1. Review Documentation
```bash
cd HashPledge/
cat docs/DEVPOST.md          # Problem statement, solution, novelty
cat docs/PROTOCOL.md         # Technical specification
cat docs/THREAT_MODEL.md     # Security analysis
cat docs/DEMO_SCRIPT.md      # 3-minute presentation guide
```

### 2. Review Proof Pack
```bash
# Find latest proof pack
ls -l artifacts/proof/

# View manifest (test results summary)
cat artifacts/proof/*devpost-final*/MANIFEST.md

# Check constitutional compliance
grep -E "(PASS|FAIL)" artifacts/proof/*devpost-final*/enforcement/*.log
```

### 3. Review Demo Outputs
```bash
# View canonical JSON outputs (5 scenarios)
ls artifacts/demo_outputs/canonical/

# Verify determinism (hash signatures)
cat artifacts/demo_outputs/canonical_hashes.txt

# Read demo execution log
cat artifacts/demo_outputs/demo_all.log
```

### 4. Run Tests (Online, Requires Docker)
```bash
# Start services
make up

# Run full test suite (tsc + pytest + playwright)
make test

# Run comprehensive demo
./scripts/demo_all.sh

# Generate new proof pack
make proof MILESTONE=devpost-final
```

## Constitutional Compliance

This submission enforces **zero tolerance** for:
- ❌ Skipped tests (pytest + playwright)
- ❌ Flaky tests (retries=0)
- ❌ Unstable selectors (data-testid only)
- ❌ Non-determinism (FIXED_NOW_UNIX + SEED)

**Expected Results**:
- TypeScript: 0 errors
- Pytest: failed=0, skipped=0
- Playwright: failed=0, skipped=0, retries=0

See `artifacts/proof/*devpost-final*/MANIFEST.md` for actual results.

## Key Features Implemented

**MILESTONE 1: Equivocation Detection**  
- UTXO fingerprinting (SHA256 of sorted input outpoints)
- Conflict detection on issuance
- Both receipts marked EQUIVOCATED, bonds slashed

**MILESTONE 2: Reorg Handling**  
- Anchor validation via getblockhash comparison
- ANCHOR_REORGED status when anchor block orphaned
- Bond neutralization (released, not slashed) — not miner's fault

**MILESTONE 3: Bond Capacity**  
- Finite capacity tracking (available = capacity - reserved - slashed)
- HTTP 409 INSUFFICIENT_BOND refusal (machine-readable)
- Topup endpoint (demo-only, feature-flagged)

**MILESTONE 4: Devpost Final**  
- Comprehensive demo scripts (5 scenarios)
- Deterministic proof pack generation
- Complete documentation suite
- Offline-verifiable submission bundle

## File Structure

```
HashPledge/
├── backend/              # FastAPI Python backend
├── frontend/             # React + TypeScript frontend
├── e2e/                  # Playwright E2E tests
├── scripts/              # Demo scripts + CI gates
├── docs/                 # Protocol documentation
├── artifacts/
│   ├── proof/            # Proof packs with test results
│   └── demo_outputs/     # Canonical JSON + hashes
├── docker-compose.yml    # Full stack orchestration
├── Makefile              # Build/test/demo commands
└── SUBMISSION_README.md  # This file
```

## Tech Stack

- **Bitcoin Core 24** (regtest mode, JSON-RPC)
- **FastAPI** (Python 3.11, async API)
- **SQLite** (receipts, intents, miner ledger)
- **secp256k1** (ECDSA via coincurve)
- **React 18 + TypeScript + Vite** (frontend)
- **Playwright** (E2E testing via MCP wrapper)

## License

MIT — Hackathon prototype, not for production use with real funds.

---

**Generated:** $(date -u +"%Y-%m-%d %H:%M:%S UTC")  
**Bundle:** HashPledge_submission_${TIMESTAMP}.zip
EOF

echo "  ✓ SUBMISSION_README.md created"

# Create zip bundle
echo "[6/6] Creating ZIP archive..."
cd "$TEMP_ROOT"
zip -r "../$BUNDLE_NAME" HashPledge/ -q
cd - >/dev/null

# Get file size
BUNDLE_SIZE=$(du -h "$BUNDLE_DIR/$BUNDLE_NAME" | cut -f1)

# Cleanup temp directory
rm -rf "$TEMP_ROOT"

echo ""
echo "======================================"
echo "  ✅ SUBMISSION BUNDLE COMPLETE"
echo "======================================"
echo ""
echo "Location: $BUNDLE_DIR/$BUNDLE_NAME"
echo "Size: $BUNDLE_SIZE"
echo ""
echo "Contents:"
unzip -l "$BUNDLE_DIR/$BUNDLE_NAME" | head -30
echo ""
echo "Verification Commands:"
echo "  1. unzip $BUNDLE_NAME"
echo "  2. cd HashPledge"
echo "  3. cat SUBMISSION_README.md"
echo "  4. cat docs/DEVPOST.md"
echo "  5. cat artifacts/proof/*devpost-final*/MANIFEST.md"
echo ""
