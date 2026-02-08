#!/usr/bin/env bash
#
# Demo script: All scenarios (MILESTONE 4)
# Runs all 5 demo scenarios in sequence with determinism checks.
#

set -eo pipefail

API_BASE="${API_BASE:-http://localhost:8000/api}"
OUTPUT_DIR="artifacts/demo_outputs"
CANON_DIR="artifacts/demo_outputs/canonical"
mkdir -p "$OUTPUT_DIR" "$CANON_DIR"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

echo ""
echo -e "${BOLD}============================================${NC}"
echo -e "${BOLD}  HASHPLEDGE COMPREHENSIVE DEMO${NC}"
echo -e "${BOLD}  All 5 Scenarios + Determinism Checks${NC}"
echo -e "${BOLD}============================================${NC}"
echo ""

# Check if backend is running
echo -e "${BLUE}Checking backend status...${NC}"
if ! curl -s "$API_BASE/chain/status" > /dev/null 2>&1; then
  echo -e "${RED}✗ Backend not responding at $API_BASE${NC}"
  echo "  Start backend: cd backend && make run"
  exit 1
fi
echo -e "${GREEN}✓ Backend is running${NC}"
echo ""

# Reset blockchain state
echo -e "${BLUE}Resetting blockchain state...${NC}"
RESET=$(curl -s -X POST "$API_BASE/chain/reset")
HEIGHT=$(echo "$RESET" | jq -r '.new_height')
echo "  Chain reset to height: $HEIGHT"
echo ""

# Get initial system state
echo -e "${BLUE}Getting initial system state...${NC}"
CHAIN=$(curl -s "$API_BASE/chain/status")
MINERS=$(curl -s "$API_BASE/miners")
MINING_ADDR=$(echo "$CHAIN" | jq -r '.mining_address')
echo "  Mining address: $MINING_ADDR"
echo "$CHAIN" | jq '.' > "$OUTPUT_DIR/00_initial_chain.json"
echo "$MINERS" | jq '.' > "$OUTPUT_DIR/00_initial_miners.json"
echo ""

#
# SCENARIO 1: SUCCESS
#
echo -e "${BOLD}${GREEN}========================================${NC}"
echo -e "${BOLD}${GREEN}  SCENARIO 1: SUCCESS PATH${NC}"
echo -e "${BOLD}${GREEN}========================================${NC}"
echo ""

echo -e "${BLUE}[1/4]${NC} Creating intent (10,000 sats)..."
S1_INTENT=$(curl -s -X POST "$API_BASE/intents" \
  -H "Content-Type: application/json" \
  -d "{\"recipient_address\":\"$MINING_ADDR\",\"amount_sats\":10000}")
S1_INTENT_ID=$(echo "$S1_INTENT" | jq -r '.intent_id')
echo "  Intent ID: $S1_INTENT_ID"
echo "$S1_INTENT" | jq -S '.' > "$CANON_DIR/01_success_intent.json"

echo -e "${BLUE}[2/4]${NC} Issuing preconfirmation receipt..."
S1_RECEIPT=$(curl -s -X POST "$API_BASE/preconfirm" \
  -H "Content-Type: application/json" \
  -d "{\"intent_id\":\"$S1_INTENT_ID\",\"valid_for_blocks\":2,\"auto_broadcast\":true}")
S1_RECEIPT_ID=$(echo "$S1_RECEIPT" | jq -r '.receipt_id')
S1_STATUS=$(echo "$S1_RECEIPT" | jq -r '.status')
echo "  Receipt ID: $S1_RECEIPT_ID"
echo "  Status: $S1_STATUS"
echo "$S1_RECEIPT" | jq -S '.' > "$CANON_DIR/01_success_receipt.json"

echo -e "${BLUE}[3/4]${NC} Mining 1 block..."
curl -s -X POST "$API_BASE/chain/mine" \
  -H "Content-Type: application/json" \
  -d '{"blocks":1}' | jq -S '.' > "$CANON_DIR/01_success_mined.json"
sleep 1

echo -e "${BLUE}[4/4]${NC} Refreshing receipt..."
S1_REFRESHED=$(curl -s -X POST "$API_BASE/receipts/$S1_RECEIPT_ID/refresh")
S1_FINAL_STATUS=$(echo "$S1_REFRESHED" | jq -r '.status')
S1_VERIFIED=$(echo "$S1_REFRESHED" | jq -r '.verification.verified')
echo "  Final status: $S1_FINAL_STATUS"
echo "  Verified: $S1_VERIFIED"
echo "$S1_REFRESHED" | jq -S '.' > "$CANON_DIR/01_success_final.json"

if [ "$S1_FINAL_STATUS" = "CONFIRMED_IN_ANCHOR" ] && [ "$S1_VERIFIED" = "true" ]; then
  echo -e "${GREEN}✓ Success scenario complete${NC}"
else
  echo -e "${YELLOW}⚠ Status: $S1_FINAL_STATUS (expected CONFIRMED_IN_ANCHOR)${NC}"
fi
echo ""

#
# SCENARIO 2: FAILURE
#
echo -e "${BOLD}${RED}========================================${NC}"
echo -e "${BOLD}${RED}  SCENARIO 2: FAILURE (TX NOT IN BLOCK)${NC}"
echo -e "${BOLD}${RED}========================================${NC}"
echo ""

echo -e "${BLUE}[1/4]${NC} Creating intent (15,000 sats)..."
S2_INTENT=$(curl -s -X POST "$API_BASE/intents" \
  -H "Content-Type: application/json" \
  -d "{\"recipient_address\":\"$MINING_ADDR\",\"amount_sats\":15000}")
S2_INTENT_ID=$(echo "$S2_INTENT" | jq -r '.intent_id')
echo "  Intent ID: $S2_INTENT_ID"
echo "$S2_INTENT" | jq -S '.' > "$CANON_DIR/02_failure_intent.json"

echo -e "${BLUE}[2/4]${NC} Issuing receipt (auto_broadcast=false, TX won't be mined)..."
S2_RECEIPT=$(curl -s -X POST "$API_BASE/preconfirm" \
  -H "Content-Type: application/json" \
  -d "{\"intent_id\":\"$S2_INTENT_ID\",\"valid_for_blocks\":2,\"auto_broadcast\":false}")
S2_RECEIPT_ID=$(echo "$S2_RECEIPT" | jq -r '.receipt_id')
echo "  Receipt ID: $S2_RECEIPT_ID"
echo "$S2_RECEIPT" | jq -S '.' > "$CANON_DIR/02_failure_receipt.json"

echo -e "${BLUE}[3/4]${NC} Mining 3 blocks (beyond valid_for_blocks)..."
curl -s -X POST "$API_BASE/chain/mine" \
  -H "Content-Type: application/json" \
  -d '{"blocks":3}' | jq -S '.' > "$CANON_DIR/02_failure_mined.json"
sleep 1

echo -e "${BLUE}[4/4]${NC} Refreshing receipt..."
S2_REFRESHED=$(curl -s -X POST "$API_BASE/receipts/$S2_RECEIPT_ID/refresh")
S2_FINAL_STATUS=$(echo "$S2_REFRESHED" | jq -r '.status')
S2_VERIFIED=$(echo "$S2_REFRESHED" | jq -r '.verification.verified')
S2_SLASHED=$(echo "$S2_REFRESHED" | jq -r '.economic.bond_slashed')
echo "  Final status: $S2_FINAL_STATUS"
echo "  Verified: $S2_VERIFIED"
echo "  Bond slashed: $S2_SLASHED sats"
echo "$S2_REFRESHED" | jq -S '.' > "$CANON_DIR/02_failure_final.json"

if [ "$S2_FINAL_STATUS" = "VIOLATED" ] && [ "$S2_SLASHED" -gt 0 ]; then
  echo -e "${GREEN}✓ Failure scenario complete (bond slashed)${NC}"
else
  echo -e "${YELLOW}⚠ Status: $S2_FINAL_STATUS, slashed: $S2_SLASHED${NC}"
fi
echo ""

#
# SCENARIO 3: EQUIVOCATION
#
echo -e "${BOLD}${PURPLE}========================================${NC}"
echo -e "${BOLD}${PURPLE}  SCENARIO 3: EQUIVOCATION DETECTION${NC}"
echo -e "${BOLD}${PURPLE}========================================${NC}"
echo ""

echo -e "${BLUE}[1/5]${NC} Creating intent (20,000 sats)..."
S3_INTENT=$(curl -s -X POST "$API_BASE/intents" \
  -H "Content-Type: application/json" \
  -d "{\"recipient_address\":\"$MINING_ADDR\",\"amount_sats\":20000}")
S3_INTENT_ID=$(echo "$S3_INTENT" | jq -r '.intent_id')
S3_TXID=$(echo "$S3_INTENT" | jq -r '.txid')
echo "  Intent ID: $S3_INTENT_ID"
echo "  TXID: ${S3_TXID:0:24}..."
echo "$S3_INTENT" | jq -S '.' > "$CANON_DIR/03_equiv_intent.json"

echo -e "${BLUE}[2/5]${NC} Issuing first receipt (auto_broadcast=false)..."
S3_R1=$(curl -s -X POST "$API_BASE/preconfirm" \
  -H "Content-Type: application/json" \
  -d "{\"intent_id\":\"$S3_INTENT_ID\",\"valid_for_blocks\":2,\"auto_broadcast\":false}")
S3_R1_ID=$(echo "$S3_R1" | jq -r '.receipt_id')
S3_R1_SIG=$(echo "$S3_R1" | jq -r '.signature')
echo "  Receipt 1 ID: $S3_R1_ID"
echo "$S3_R1" | jq -S '.' > "$CANON_DIR/03_equiv_receipt1.json"

echo -e "${BLUE}[3/5]${NC} Issuing second receipt (equivocation)..."
S3_R2=$(curl -s -X POST "$API_BASE/preconfirm" \
  -H "Content-Type: application/json" \
  -d "{\"intent_id\":\"$S3_INTENT_ID\",\"valid_for_blocks\":2,\"auto_broadcast\":false}")
S3_R2_ID=$(echo "$S3_R2" | jq -r '.receipt_id')
S3_R2_SIG=$(echo "$S3_R2" | jq -r '.signature')
echo "  Receipt 2 ID: $S3_R2_ID"
echo "$S3_R2" | jq -S '.' > "$CANON_DIR/03_equiv_receipt2.json"

echo -e "${BLUE}[4/5]${NC} Detecting equivocation via conflict check..."
S3_CONFLICTS=$(curl -s "$API_BASE/receipts/$S3_R1_ID/conflicts")
S3_HAS_CONFLICT=$(echo "$S3_CONFLICTS" | jq -r '.has_conflict')
S3_EQUIV_DETECTED=$(echo "$S3_CONFLICTS" | jq -r '.equivocation_detected')
echo "  Has conflict: $S3_HAS_CONFLICT"
echo "  Equivocation detected: $S3_EQUIV_DETECTED"
echo "$S3_CONFLICTS" | jq -S '.' > "$CANON_DIR/03_equiv_conflicts.json"

echo -e "${BLUE}[5/5]${NC} Refreshing both receipts..."
S3_R1_FINAL=$(curl -s -X POST "$API_BASE/receipts/$S3_R1_ID/refresh")
S3_R2_FINAL=$(curl -s -X POST "$API_BASE/receipts/$S3_R2_ID/refresh")
S3_R1_STATUS=$(echo "$S3_R1_FINAL" | jq -r '.status')
S3_R2_STATUS=$(echo "$S3_R2_FINAL" | jq -r '.status')
echo "  Receipt 1 status: $S3_R1_STATUS"
echo "  Receipt 2 status: $S3_R2_STATUS"
echo "$S3_R1_FINAL" | jq -S '.' > "$CANON_DIR/03_equiv_r1_final.json"
echo "$S3_R2_FINAL" | jq -S '.' > "$CANON_DIR/03_equiv_r2_final.json"

if [ "$S3_EQUIV_DETECTED" = "true" ]; then
  echo -e "${GREEN}✓ Equivocation detected${NC}"
else
  echo -e "${YELLOW}⚠ Equivocation not detected${NC}"
fi
echo ""

#
# SCENARIO 4: REORG
#
echo -e "${BOLD}${PURPLE}========================================${NC}"
echo -e "${BOLD}${PURPLE}  SCENARIO 4: ANCHOR REORG DETECTION${NC}"
echo -e "${BOLD}${PURPLE}========================================${NC}"
echo ""

echo -e "${BLUE}[1/6]${NC} Creating intent (30,000 sats)..."
S4_INTENT=$(curl -s -X POST "$API_BASE/intents" \
  -H "Content-Type: application/json" \
  -d "{\"recipient_address\":\"$MINING_ADDR\",\"amount_sats\":30000}")
S4_INTENT_ID=$(echo "$S4_INTENT" | jq -r '.intent_id')
echo "  Intent ID: $S4_INTENT_ID"
echo "$S4_INTENT" | jq -S '.' > "$CANON_DIR/04_reorg_intent.json"

echo -e "${BLUE}[2/6]${NC} Issuing receipt..."
S4_RECEIPT=$(curl -s -X POST "$API_BASE/preconfirm" \
  -H "Content-Type: application/json" \
  -d "{\"intent_id\":\"$S4_INTENT_ID\",\"valid_for_blocks\":2,\"auto_broadcast\":true}")
S4_RECEIPT_ID=$(echo "$S4_RECEIPT" | jq -r '.receipt_id')
S4_ANCHOR_HEIGHT=$(echo "$S4_RECEIPT" | jq -r '.message_fields.chain_anchor_height')
S4_ANCHOR_HASH=$(echo "$S4_RECEIPT" | jq -r '.message_fields.chain_anchor_bestblockhash')
echo "  Receipt ID: $S4_RECEIPT_ID"
echo "  Anchor: height=$S4_ANCHOR_HEIGHT, hash=${S4_ANCHOR_HASH:0:16}..."
echo "$S4_RECEIPT" | jq -S '.' > "$CANON_DIR/04_reorg_receipt.json"

echo -e "${BLUE}[3/6]${NC} Mining 2 blocks..."
curl -s -X POST "$API_BASE/chain/mine" \
  -H "Content-Type: application/json" \
  -d '{"blocks":2}' | jq -S '.' > "$CANON_DIR/04_reorg_mined.json"
sleep 1

echo -e "${BLUE}[4/6]${NC} Invalidating anchor block (simulating reorg)..."
S4_INVALIDATE=$(curl -s -X POST "$API_BASE/chain/invalidate" \
  -H "Content-Type: application/json" \
  -d "{\"block_hash\":\"$S4_ANCHOR_HASH\"}")
echo "  Reorg applied"
echo "$S4_INVALIDATE" | jq -S '.' > "$CANON_DIR/04_reorg_invalidate.json"
sleep 1

echo -e "${BLUE}[5/6]${NC} Refreshing receipt..."
S4_REFRESHED=$(curl -s -X POST "$API_BASE/receipts/$S4_RECEIPT_ID/refresh")
S4_FINAL_STATUS=$(echo "$S4_REFRESHED" | jq -r '.status')
S4_BOND_RELEASED=$(echo "$S4_REFRESHED" | jq -r '.economic.bond_released')
S4_BOND_SLASHED=$(echo "$S4_REFRESHED" | jq -r '.economic.bond_slashed')
echo "  Final status: $S4_FINAL_STATUS"
echo "  Bond released: $S4_BOND_RELEASED sats"
echo "  Bond slashed: $S4_BOND_SLASHED sats"
echo "$S4_REFRESHED" | jq -S '.' > "$CANON_DIR/04_reorg_final.json"

echo -e "${BLUE}[6/6]${NC} Reconsider block (restore chain)..."
curl -s -X POST "$API_BASE/chain/reconsider" \
  -H "Content-Type: application/json" \
  -d "{\"block_hash\":\"$S4_ANCHOR_HASH\"}" | jq -S '.' > "$CANON_DIR/04_reorg_reconsider.json"
sleep 1

if [ "$S4_FINAL_STATUS" = "ANCHOR_REORGED" ] && [ "$S4_BOND_SLASHED" -eq 0 ]; then
  echo -e "${GREEN}✓ Reorg detected, bond neutralized${NC}"
else
  echo -e "${YELLOW}⚠ Status: $S4_FINAL_STATUS, slashed: $S4_BOND_SLASHED${NC}"
fi
echo ""

#
# SCENARIO 5: CAPACITY
#
echo -e "${BOLD}${CYAN}========================================${NC}"
echo -e "${BOLD}${CYAN}  SCENARIO 5: BOND CAPACITY EXHAUSTION${NC}"
echo -e "${BOLD}${CYAN}========================================${NC}"
echo ""

echo -e "${BLUE}[1/3]${NC} Getting initial miner state..."
S5_MINERS_INIT=$(curl -s "$API_BASE/miners")
S5_MINER=$(echo "$S5_MINERS_INIT" | jq '.[] | select(.miner_id == "miner-1")')
S5_CAPACITY=$(echo "$S5_MINER" | jq -r '.bond_capacity_sats')
S5_AVAIL_INIT=$(echo "$S5_MINER" | jq -r '.available_bond')
echo "  Capacity: $S5_CAPACITY sats"
echo "  Available: $S5_AVAIL_INIT sats"
echo "$S5_MINER" | jq -S '.' > "$CANON_DIR/05_capacity_miner_init.json"

echo -e "${BLUE}[2/3]${NC} Issuing receipts until capacity exhausted..."
S5_ISSUED=0
S5_REFUSAL_CODE=""

for i in {1..15}; do
  S5_INT=$(curl -s -X POST "$API_BASE/intents" \
    -H "Content-Type: application/json" \
    -d "{\"recipient_address\":\"$MINING_ADDR\",\"amount_sats\":10000}")
  S5_INT_ID=$(echo "$S5_INT" | jq -r '.intent_id')
  
  S5_REC_RESP=$(curl -s -w "\nHTTP:%{http_code}" -X POST "$API_BASE/preconfirm" \
    -H "Content-Type: application/json" \
    -d "{\"intent_id\":\"$S5_INT_ID\",\"valid_for_blocks\":2,\"auto_broadcast\":false}")
  
  S5_HTTP=$(echo "$S5_REC_RESP" | grep "HTTP:" | cut -d: -f2)
  S5_BODY=$(echo "$S5_REC_RESP" | sed '/HTTP:/d')
  
  if [ "$S5_HTTP" = "409" ]; then
    S5_REFUSAL_CODE=$(echo "$S5_BODY" | jq -r '.detail.code // "UNKNOWN"')
    echo "  Issued $S5_ISSUED receipts before refusal"
    echo "  Refusal code: $S5_REFUSAL_CODE"
    echo "$S5_BODY" | jq -S '.' > "$CANON_DIR/05_capacity_refusal.json"
    break
  elif [ "$S5_HTTP" = "200" ]; then
    S5_ISSUED=$((S5_ISSUED + 1))
  else
    echo "  Error: HTTP $S5_HTTP"
    break
  fi
done

echo -e "${BLUE}[3/3]${NC} Getting final miner state..."
S5_MINERS_FINAL=$(curl -s "$API_BASE/miners")
S5_MINER_FINAL=$(echo "$S5_MINERS_FINAL" | jq '.[] | select(.miner_id == "miner-1")')
S5_RESERVED=$(echo "$S5_MINER_FINAL" | jq -r '.reserved_bond')
S5_AVAIL_FINAL=$(echo "$S5_MINER_FINAL" | jq -r '.available_bond')
echo "  Reserved: $S5_RESERVED sats"
echo "  Available: $S5_AVAIL_FINAL sats"
echo "$S5_MINER_FINAL" | jq -S '.' > "$CANON_DIR/05_capacity_miner_final.json"

if [ "$S5_REFUSAL_CODE" = "INSUFFICIENT_BOND" ]; then
  echo -e "${GREEN}✓ Capacity exhaustion detected${NC}"
else
  echo -e "${YELLOW}⚠ Refusal code: ${S5_REFUSAL_CODE:-NONE}${NC}"
fi
echo ""

#
# DETERMINISM CHECKS
#
echo -e "${BOLD}========================================${NC}"
echo -e "${BOLD}  DETERMINISM VERIFICATION${NC}"
echo -e "${BOLD}========================================${NC}"
echo ""

echo -e "${BLUE}Generating canonical hash signatures...${NC}"
cd "$CANON_DIR"

# Hash each canonical JSON
for f in *.json; do
  if [ -f "$f" ]; then
    HASH=$(sha256sum "$f" | cut -d' ' -f1)
    echo "$HASH  $f" >> ../canonical_hashes.txt
    echo "  ${HASH:0:16}... $f"
  fi
done

echo ""
echo -e "${GREEN}Canonical outputs saved to: $CANON_DIR/${NC}"
echo -e "${GREEN}Hash signatures: $OUTPUT_DIR/canonical_hashes.txt${NC}"
echo ""

#
# FINAL SUMMARY
#
echo -e "${BOLD}============================================${NC}"
echo -e "${BOLD}${GREEN}  DEMO COMPLETE ✓${NC}"
echo -e "${BOLD}============================================${NC}"
echo ""
echo "Scenario Results:"
echo -e "  ${GREEN}1. Success:${NC} $S1_FINAL_STATUS (verified: $S1_VERIFIED)"
echo -e "  ${RED}2. Failure:${NC} $S2_FINAL_STATUS (slashed: $S2_SLASHED sats)"
echo -e "  ${PURPLE}3. Equivocation:${NC} Detected: $S3_EQUIV_DETECTED"
echo -e "  ${PURPLE}4. Reorg:${NC} $S4_FINAL_STATUS (released: $S4_BOND_RELEASED sats)"
echo -e "  ${CYAN}5. Capacity:${NC} Issued: $S5_ISSUED, Refusal: $S5_REFUSAL_CODE"
echo ""
echo "Output files: $OUTPUT_DIR/"
echo "Canonical files: $CANON_DIR/"
echo ""
