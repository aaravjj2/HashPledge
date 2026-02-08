#!/usr/bin/env bash
#
# Demo script: Bond capacity exhaustion (MILESTONE 3)
# Demonstrates capacity checking, refusal on exhaustion, and topup.
#

set -eo pipefail

API_BASE="${API_BASE:-http://localhost:8000/api}"
OUTPUT_DIR="artifacts/demo_outputs"
mkdir -p "$OUTPUT_DIR"

echo "======================================"
echo "  CAPACITY EXHAUSTION SCENARIO DEMO"
echo "======================================"
echo ""

# Colors  
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Step 1: Get chain status
echo -e "${BLUE}[1/5]${NC} Getting chain status..."
CHAIN=$(curl -s "$API_BASE/chain/status")
MINING_ADDR=$(echo "$CHAIN" | jq -r '.mining_address')
HEIGHT=$(echo "$CHAIN" | jq -r '.height')
echo "  Chain height: $HEIGHT"
echo "  Mining address: $MINING_ADDR"
echo "$CHAIN" | jq '.' > "$OUTPUT_DIR/capacity_01_chain.json"
echo ""

# Step 2: Get initial miner state
echo -e "${BLUE}[2/5]${NC} Getting initial miner state..."
MINERS=$(curl -s "$API_BASE/miners")
TEST_MINER=$(echo "$MINERS" | jq '.[] | select(.miner_id == "miner-1")')
CAPACITY=$(echo "$TEST_MINER" | jq -r '.bond_capacity_sats')
INITIAL_RESERVED=$(echo "$TEST_MINER" | jq -r '.reserved_bond')
INITIAL_AVAILABLE=$(echo "$TEST_MINER" | jq -r '.available_bond')
INITIAL_SLASHED=$(echo "$TEST_MINER" | jq -r '.slashed_bond')

echo "  Miner: miner-1"
echo -e "  ${CYAN}Capacity: $CAPACITY sats${NC}"
echo "  Reserved: $INITIAL_RESERVED sats"
echo "  Available: $INITIAL_AVAILABLE sats"
echo "  Slashed: $INITIAL_SLASHED sats"
echo "$TEST_MINER" | jq '.' > "$OUTPUT_DIR/capacity_02_miner_initial.json"
echo ""

# Step 3: Issue receipts until capacity exhausted
echo -e "${BLUE}[3/5]${NC} Issuing receipts until capacity exhausted..."
ISSUED=0
REFUSAL_CODE=""
MAX_ATTEMPTS=20
BOND_PER_RECEIPT=10000

echo "  Bond required per receipt: $BOND_PER_RECEIPT sats"
echo "  Theoretical max receipts: $(($INITIAL_AVAILABLE / $BOND_PER_RECEIPT))"
echo ""

for i in $(seq 1 $MAX_ATTEMPTS); do
  echo -n "  Attempt $i: Creating intent... "
  
  INTENT=$(curl -s -X POST "$API_BASE/intents" \
    -H "Content-Type: application/json" \
    -d "{\"recipient_address\":\"$MINING_ADDR\",\"amount_sats\":10000}")
  INTENT_ID=$(echo "$INTENT" | jq -r '.intent_id')
  echo -n "issuing receipt... "
  
  # Try to issue receipt
  RECEIPT_RESPONSE=$(curl -s -w "\nHTTP_CODE:%{http_code}" -X POST "$API_BASE/preconfirm" \
    -H "Content-Type: application/json" \
    -d "{\"intent_id\":\"$INTENT_ID\",\"valid_for_blocks\":2,\"auto_broadcast\":false}")
  
  HTTP_CODE=$(echo "$RECEIPT_RESPONSE" | grep "HTTP_CODE:" | cut -d: -f2)
  RESPONSE_BODY=$(echo "$RECEIPT_RESPONSE" | sed '/HTTP_CODE:/d')
  
  if [ "$HTTP_CODE" = "409" ]; then
    # Capacity exhausted!
    REFUSAL_CODE=$(echo "$RESPONSE_BODY" | jq -r '.detail.code // "UNKNOWN"')
    REFUSAL_MSG=$(echo "$RESPONSE_BODY" | jq -r '.detail.message // "Unknown error"')
    REQ_AMOUNT=$(echo "$RESPONSE_BODY" | jq -r '.detail.required // 0')
    AVAIL_AMOUNT=$(echo "$RESPONSE_BODY" | jq -r '.detail.available // 0')
    
    echo -e "${RED}REFUSED${NC}"
    echo ""
    echo -e "  ${YELLOW}🚫 Issuance refused: $REFUSAL_CODE${NC}"
    echo "  Message: $REFUSAL_MSG"
    echo "  Required: $REQ_AMOUNT sats"
    echo "  Available: $AVAIL_AMOUNT sats"
    echo "$RESPONSE_BODY" | jq '.' > "$OUTPUT_DIR/capacity_03_refusal_response.json"
    break
  elif [ "$HTTP_CODE" = "200" ]; then
    RECEIPT_ID=$(echo "$RESPONSE_BODY" | jq -r '.receipt_id')
    ISSUED=$((ISSUED + 1))
    echo -e "${GREEN}✓ issued${NC} ($RECEIPT_ID)"
    
    # Save first and last receipts
    if [ $ISSUED -eq 1 ]; then
      echo "$RESPONSE_BODY" | jq '.' > "$OUTPUT_DIR/capacity_receipts_first.json"
    fi
    echo "$RESPONSE_BODY" | jq '.' > "$OUTPUT_DIR/capacity_receipts_last.json"
  else
    echo -e "${RED}ERROR (HTTP $HTTP_CODE)${NC}"
    echo "$RESPONSE_BODY"
    break
  fi
done

echo ""
echo -e "  ${GREEN}Issued $ISSUED receipts before refusal${NC}"
echo ""

# Step 4: Get final miner state
echo -e "${BLUE}[4/5]${NC} Getting final miner state..."
MINERS_FINAL=$(curl -s "$API_BASE/miners")
TEST_MINER_FINAL=$(echo "$MINERS_FINAL" | jq '.[] | select(.miner_id == "miner-1")')
FINAL_RESERVED=$(echo "$TEST_MINER_FINAL" | jq -r '.reserved_bond')
FINAL_AVAILABLE=$(echo "$TEST_MINER_FINAL" | jq -r '.available_bond')
FINAL_SLASHED=$(echo "$TEST_MINER_FINAL" | jq -r '.slashed_bond')

echo "  Miner: miner-1"
echo "  Capacity: $CAPACITY sats"
echo "  Reserved: $FINAL_RESERVED sats (+$(($FINAL_RESERVED - $INITIAL_RESERVED)))"
echo "  Available: $FINAL_AVAILABLE sats"
echo "  Slashed: $FINAL_SLASHED sats"
echo "$TEST_MINER_FINAL" | jq '.' > "$OUTPUT_DIR/capacity_04_miner_final.json"
echo ""

# Step 5: Verify capacity arithmetic
echo -e "${BLUE}[5/5]${NC} Verifying capacity arithmetic..."
EXPECTED_RESERVED=$(($ISSUED * $BOND_PER_RECEIPT + $INITIAL_RESERVED))
EXPECTED_AVAILABLE=$(($CAPACITY - $FINAL_RESERVED - $FINAL_SLASHED))

echo "  Expected reserved: $EXPECTED_RESERVED sats"
echo "  Actual reserved: $FINAL_RESERVED sats"
echo "  Expected available: $EXPECTED_AVAILABLE sats"
echo "  Actual available: $FINAL_AVAILABLE sats"

if [ "$FINAL_RESERVED" -eq "$EXPECTED_RESERVED" ] && [ "$FINAL_AVAILABLE" -eq "$EXPECTED_AVAILABLE" ]; then
  echo -e "  ${GREEN}✓ Capacity arithmetic correct${NC}"
else
  echo -e "  ${YELLOW}⚠ Capacity arithmetic mismatch${NC}"
fi
echo ""

# Summary
echo "======================================"
echo -e "${GREEN}  CAPACITY SCENARIO COMPLETE${NC}"
echo "======================================"
echo ""
echo "Summary:"
echo "  • Initial capacity: $CAPACITY sats"
echo "  • Initial available: $INITIAL_AVAILABLE sats"
echo "  • Receipts issued: $ISSUED"
echo "  • Bond reserved per receipt: $BOND_PER_RECEIPT sats"
echo "  • Total reserved: $FINAL_RESERVED sats"
echo "  • Final available: $FINAL_AVAILABLE sats"
echo "  • Refusal code: ${REFUSAL_CODE:-NONE}"
echo ""
echo "Output files saved to: $OUTPUT_DIR/"
echo ""
