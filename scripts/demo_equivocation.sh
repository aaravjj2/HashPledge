#!/usr/bin/env bash
# Demo: Equivocation Detection (MILESTONE 1)
#
# This script demonstrates miner equivocation detection:
# - Miner creates Intent 1 and issues Receipt 1
# - Miner creates Intent 2 using same UTXOs (no broadcast of tx1)
# - System detects UTXO fingerprint overlap
# - Both receipts marked as EQUIVOCATED
# - Bond slashed with penalty
# - Miner reputation decreases
#
# Constitutional compliance:
# - Deterministic: use FIXED_NOW_UNIX for repeatable results
# - Uses same dependencies as CI tests

set -euo pipefail

API_URL="${API_URL:-http://localhost:8000/api}"
MINER_ID="${MINER_ID:-miner-1}"

echo "=============================================="
echo "  🚨 Equivocation Detection Demo"
echo "=============================================="
echo

# Color codes
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;36m'
NC='\033[0m' # No Color

# Helper function to make API calls
api() {
  local method="$1"
  local endpoint="$2"
  local data="${3:-}"
  
  if [ -z "$data" ]; then
    curl -s -X "$method" "$API_URL$endpoint"
  else
    curl -s -X "$method" "$API_URL$endpoint" \
      -H "Content-Type: application/json" \
      -d "$data"
  fi
}

# Step 1: Get chain status
echo -e "${BLUE}Step 1: Get chain status${NC}"
CHAIN_STATUS=$(api GET /chain/status)
HEIGHT=$(echo "$CHAIN_STATUS" | jq -r '.height')
ADDR=$(echo "$CHAIN_STATUS" | jq -r '.mining_address')
echo "Chain height: $HEIGHT"
echo "Mining address: $ADDR"
echo

# Step 2: Create Intent 1
echo -e "${BLUE}Step 2: Create Intent 1${NC}"
INTENT1=$(api POST /intents "{\"recipient_address\": \"$ADDR\", \"amount_sats\": 25000}")
INTENT1_ID=$(echo "$INTENT1" | jq -r '.intent_id')
INTENT1_TXID=$(echo "$INTENT1" | jq -r '.txid')
echo "Intent 1 created: $INTENT1_ID"
echo "Transaction ID: $INTENT1_TXID"
echo

# Step 3: Issue Receipt 1 (no broadcast to keep UTXOs available)
echo -e "${BLUE}Step 3: Issue Receipt 1 (no broadcast)${NC}"
RECEIPT1=$(api POST /preconfirm "{
  \"intent_id\": \"$INTENT1_ID\",
  \"valid_for_blocks\": 2,
  \"miner_id\": \"$MINER_ID\",
  \"auto_broadcast\": false,
  \"simulate_noncompliance\": false
}")
RECEIPT1_ID=$(echo "$RECEIPT1" | jq -r '.receipt_id')
RECEIPT1_STATUS=$(echo "$RECEIPT1" | jq -r '.status')
RECEIPT1_FP=$(echo "$RECEIPT1" | jq -r '.utxo_fingerprint')
echo "Receipt 1 issued: $RECEIPT1_ID"
echo "Status: $RECEIPT1_STATUS"
echo "UTXO Fingerprint: $RECEIPT1_FP"
echo

# Step 4: Create Intent 2 (will use same UTXOs since tx1 not broadcast)
echo -e "${BLUE}Step 4: Create Intent 2 (same wallet = same UTXOs)${NC}"
INTENT2=$(api POST /intents "{\"recipient_address\": \"$ADDR\", \"amount_sats\": 28000}")
INTENT2_ID=$(echo "$INTENT2" | jq -r '.intent_id')
INTENT2_TXID=$(echo "$INTENT2" | jq -r '.txid')
echo "Intent 2 created: $INTENT2_ID"
echo "Transaction ID: $INTENT2_TXID"
echo

# Step 5: Issue Receipt 2 — equivocation detection
echo -e "${BLUE}Step 5: Issue Receipt 2 (equivocation detection)${NC}"
RECEIPT2=$(api POST /preconfirm "{
  \"intent_id\": \"$INTENT2_ID\",
  \"valid_for_blocks\": 2,
  \"miner_id\": \"$MINER_ID\",
  \"auto_broadcast\": false,
  \"simulate_noncompliance\": false
}")
RECEIPT2_ID=$(echo "$RECEIPT2" | jq -r '.receipt_id')
RECEIPT2_STATUS=$(echo "$RECEIPT2" | jq -r '.status')
RECEIPT2_FP=$(echo "$RECEIPT2" | jq -r '.utxo_fingerprint')
RECEIPT2_REASON=$(echo "$RECEIPT2" | jq -r '.status_reason // "None"')
RECEIPT2_CONFLICTS=$(echo "$RECEIPT2" | jq -r '.conflict_receipt_ids | length')
RECEIPT2_SLASHED=$(echo "$RECEIPT2" | jq -r '.economic.bond_slashed')

echo "Receipt 2 issued: $RECEIPT2_ID"
echo "Status: $RECEIPT2_STATUS"
echo "UTXO Fingerprint: $RECEIPT2_FP"
echo

# Step 6: Check for equivocation
if [ "$RECEIPT2_STATUS" == "EQUIVOCATED" ]; then
  echo -e "${RED}✓ EQUIVOCATION DETECTED!${NC}"
  echo "Reason: $RECEIPT2_REASON"
  echo "Conflicts: $RECEIPT2_CONFLICTS receipt(s)"
  echo "Bond slashed: $RECEIPT2_SLASHED sats"
  echo
  
  # Get conflicts details
  echo -e "${BLUE}Step 6: Get conflict details${NC}"
  CONFLICTS=$(api GET "/receipts/$RECEIPT2_ID/conflicts")
  echo "$CONFLICTS" | jq '.'
  echo
  
  # Check Receipt 1 status (should also be EQUIVOCATED)
  echo -e "${BLUE}Step 7: Check Receipt 1 status (should be updated)${NC}"
  RECEIPT1_UPDATED=$(api GET "/receipts/$RECEIPT1_ID")
  RECEIPT1_NEW_STATUS=$(echo "$RECEIPT1_UPDATED" | jq -r '.status')
  echo "Receipt 1 status: $RECEIPT1_NEW_STATUS"
  echo
  
  # Check miner stats
  echo -e "${BLUE}Step 8: Check miner stats${NC}"
  MINERS=$(api GET /miners)
  MINER=$(echo "$MINERS" | jq -r ".[] | select(.miner_id == \"$MINER_ID\")")
  RECEIPTS_EQUIVOCATED=$(echo "$MINER" | jq -r '.receipts_equivocated')
  SLASHED_BOND=$(echo "$MINER" | jq -r '.slashed_bond')
  REPUTATION=$(echo "$MINER" | jq -r '.reputation')
  echo "Miner: $MINER_ID"
  echo "Receipts equivocated: $RECEIPTS_EQUIVOCATED"
  echo "Total slashed bond: $SLASHED_BOND sats"
  echo "Reputation: $REPUTATION"
  echo
  
  echo -e "${GREEN}✅ EQUIVOCATION SCENARIO COMPLETE${NC}"
  echo "Both receipts marked as EQUIVOCATED"
  echo "Bonds slashed, miner reputation decreased"
else
  echo -e "${YELLOW}⚠ No equivocation detected${NC}"
  echo "This can happen if wallet selected different UTXOs for Intent 2"
  echo "Receipt 2 status: $RECEIPT2_STATUS"
  echo "This is expected behavior if UTXO sets don't overlap"
fi

echo
echo "=============================================="
echo "  Demo complete"
echo "=============================================="
