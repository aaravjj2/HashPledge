#!/usr/bin/env bash
#
# Demo script: Reorg detection (MILESTONE 2)
# Demonstrates anchor reorg detection and bond neutralization.
#

set -eo pipefail

API_BASE="${API_BASE:-http://localhost:8000/api}"
OUTPUT_DIR="artifacts/demo_outputs"
mkdir -p "$OUTPUT_DIR"

echo "======================================"
echo "  REORG SCENARIO DEMO"
echo "======================================"
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
NC='\033[0m' # No Color

# Step 1: Get chain status
echo -e "${BLUE}[1/8]${NC} Getting chain status..."
CHAIN=$(curl -s "$API_BASE/chain/status")
INITIAL_HEIGHT=$(echo "$CHAIN" | jq -r '.height')
INITIAL_TIP=$(echo "$CHAIN" | jq -r '.bestblockhash')
MINING_ADDR=$(echo "$CHAIN" | jq -r '.mining_address')
echo "  Chain height: $INITIAL_HEIGHT"
echo "  Best block hash: ${INITIAL_TIP:0:16}..."
echo "  Mining address: $MINING_ADDR"
echo "$CHAIN" | jq '.' > "$OUTPUT_DIR/reorg_01_initial_chain.json"
echo ""

# Step 2: Create intent
echo -e "${BLUE}[2/8]${NC} Creating intent (40,000 sats)..."
INTENT=$(curl -s -X POST "$API_BASE/intents" \
  -H "Content-Type: application/json" \
  -d "{\"recipient_address\":\"$MINING_ADDR\",\"amount_sats\":40000}")
INTENT_ID=$(echo "$INTENT" | jq -r '.intent_id')
TXID=$(echo "$INTENT" | jq -r '.txid')
echo "  Intent ID: $INTENT_ID"
echo "  TXID: ${TXID:0:24}..."
echo "$INTENT" | jq '.' > "$OUTPUT_DIR/reorg_02_intent.json"
echo ""

# Step 3: Issue preconfirmation receipt
echo -e "${BLUE}[3/8]${NC} Issuing preconfirmation receipt (auto_broadcast=true)..."
RECEIPT=$(curl -s -X POST "$API_BASE/preconfirm" \
  -H "Content-Type: application/json" \
  -d "{\"intent_id\":\"$INTENT_ID\",\"valid_for_blocks\":2,\"auto_broadcast\":true}")
RECEIPT_ID=$(echo "$RECEIPT" | jq -r '.receipt_id')
STATUS=$(echo "$RECEIPT" | jq -r '.status')
ANCHOR_HEIGHT=$(echo "$RECEIPT" | jq -r '.message_fields.chain_anchor_height')
ANCHOR_HASH=$(echo "$RECEIPT" | jq -r '.message_fields.chain_anchor_bestblockhash')
echo "  Receipt ID: $RECEIPT_ID"
echo "  Status: $STATUS"
echo -e "  ${PURPLE}Anchor: height=$ANCHOR_HEIGHT, hash=${ANCHOR_HASH:0:16}...${NC}"
echo "$RECEIPT" | jq '.' > "$OUTPUT_DIR/reorg_03_receipt_issued.json"
echo ""

# Step 4: Mine 2 blocks
echo -e "${BLUE}[4/8]${NC} Mining 2 blocks..."
MINE_RESULT=$(curl -s -X POST "$API_BASE/chain/mine" \
  -H "Content-Type: application/json" \
  -d '{"blocks":2}')
NEW_HEIGHT=$(echo "$MINE_RESULT" | jq -r '.new_height')
echo "  New height: $NEW_HEIGHT"
echo "$MINE_RESULT" | jq '.' > "$OUTPUT_DIR/reorg_04_mined_blocks.json"
sleep 1
echo ""

# Step 5: Invalidate anchor block (cause reorg)
echo -e "${YELLOW}[5/8] Invalidating anchor block ${ANCHOR_HASH:0:16}... (simulating reorg)${NC}"
INVALIDATE_RESULT=$(curl -s -X POST "$API_BASE/chain/invalidate" \
  -H "Content-Type: application/json" \
  -d "{\"block_hash\":\"$ANCHOR_HASH\"}")
SUCCESS=$(echo "$INVALIDATE_RESULT" | jq -r '.success')
REORG_HEIGHT=$(echo "$INVALIDATE_RESULT" | jq -r '.new_height')
REORG_TIP=$(echo "$INVALIDATE_RESULT" | jq -r '.new_tip')

if [ "$SUCCESS" = "true" ]; then
  echo -e "  ${GREEN}✓ Reorg successful!${NC}"
  echo "  New height: $REORG_HEIGHT (was $NEW_HEIGHT)"
  echo "  New tip: ${REORG_TIP:0:16}..."
else
  echo -e "  ${RED}✗ Reorg failed${NC}"
  exit 1
fi
echo "$INVALIDATE_RESULT" | jq '.' > "$OUTPUT_DIR/reorg_05_invalidate.json"
sleep 1
echo ""

# Step 6: Refresh receipt to detect reorg
echo -e "${BLUE}[6/8]${NC} Refreshing receipt to check status..."
REFRESHED=$(curl -s -X POST "$API_BASE/receipts/$RECEIPT_ID/refresh")
NEW_STATUS=$(echo "$REFRESHED" | jq -r '.status')
STATUS_REASON=$(echo "$REFRESHED" | jq -r '.proofs.violation_reason // "N/A"')
BOND_RELEASED=$(echo "$REFRESHED" | jq -r '.economic.bond_released // 0')
BOND_SLASHED=$(echo "$REFRESHED" | jq -r '.economic.bond_slashed // 0')
REORG_DETECTED=$(echo "$REFRESHED" | jq -r '.proofs.reorg_detected // false')

echo "  Receipt status: $NEW_STATUS"
echo "  Status reason: $STATUS_REASON"
echo "$REFRESHED" | jq '.' > "$OUTPUT_DIR/reorg_06_receipt_refreshed.json"
echo ""

# Step 7: Verify reorg detection
echo -e "${BLUE}[7/8]${NC} Verifying reorg detection..."
if [ "$NEW_STATUS" = "ANCHOR_REORGED" ]; then
  echo -e "  ${GREEN}✓ Anchor reorg detected!${NC}"
  echo "  Bond released (neutralized): $BOND_RELEASED sats"
  echo "  Bond slashed: $BOND_SLASHED sats"
  
  if [ "$BOND_SLASHED" -eq 0 ] && [ "$BOND_RELEASED" -gt 0 ]; then
    echo -e "  ${GREEN}✓ Economics: Bond neutralized (released, not slashed)${NC}"
  else
    echo -e "  ${YELLOW}⚠ Unexpected economics${NC}"
  fi

  if [ "$REORG_DETECTED" = "true" ]; then
    ACTIVE_HASH=$(echo "$REFRESHED" | jq -r '.proofs.active_hash_at_anchor // "N/A"')
    echo "  Active hash at anchor height: ${ACTIVE_HASH:0:16}..."
    echo "  Original anchor hash: ${ANCHOR_HASH:0:16}..."
    echo -e "  ${GREEN}✓ Reorg evidence captured${NC}"
  fi
else
  echo -e "  ${YELLOW}⚠ Status: $NEW_STATUS (expected ANCHOR_REORGED)${NC}"
fi
echo ""

# Step 8: Get miner stats
echo -e "${BLUE}[8/8]${NC} Getting miner statistics..."
MINERS=$(curl -s "$API_BASE/miners")
echo "$MINERS" | jq '.' > "$OUTPUT_DIR/reorg_07_miners.json"

TEST_MINER=$(echo "$MINERS" | jq '.[] | select(.miner_id == "miner-1")')
RESERVED=$(echo "$TEST_MINER" | jq -r '.reserved_bond')
SLASHED=$(echo "$TEST_MINER" | jq -r '.slashed_bond')
REPUTATION=$(echo "$TEST_MINER" | jq -r '.reputation')

echo "  Miner: miner-1"
echo "  Reserved bond: $RESERVED sats"
echo "  Slashed bond: $SLASHED sats"
echo "  Reputation: $REPUTATION"
echo ""

echo "======================================"
echo -e "${GREEN}  REORG SCENARIO COMPLETE${NC}"
echo "======================================"
echo ""
echo "Summary:"
echo "  • Receipt anchored at height $ANCHOR_HEIGHT"
echo "  • Anchor block invalidated (reorg simulation)"
echo "  • Receipt detected reorg: $NEW_STATUS"
echo "  • Bond neutralized: $BOND_RELEASED sats released (0 slashed)"
echo ""
echo "Output files saved to: $OUTPUT_DIR/"
echo ""
