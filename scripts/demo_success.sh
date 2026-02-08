#!/usr/bin/env bash
# HashPledge Demo — Success Scenario
# Creates intent → preconfirms with auto_broadcast → mines blocks → verifies FULFILLED
set -euo pipefail

API="http://localhost:8000"
BOLD='\033[1m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
CYAN='\033[0;36m'
NC='\033[0m'

echo -e "${BOLD}${GREEN}"
echo "=============================================="
echo "  HashPledge — SUCCESS SCENARIO"
echo "=============================================="
echo -e "${NC}"

# 1. Check chain status
echo -e "${CYAN}[1/5] Checking chain status...${NC}"
STATUS=$(curl -sf "$API/api/chain/status")
HEIGHT=$(echo "$STATUS" | jq -r '.height')
MINING_ADDR=$(echo "$STATUS" | jq -r '.mining_address')
echo "  Height: $HEIGHT"
echo "  Mining address: $MINING_ADDR"
echo ""

# 2. Create intent
echo -e "${CYAN}[2/5] Creating transaction intent...${NC}"
INTENT=$(curl -sf -X POST "$API/api/intents" \
  -H "Content-Type: application/json" \
  -d "{\"recipient_address\": \"$MINING_ADDR\", \"amount_sats\": 50000}")
INTENT_ID=$(echo "$INTENT" | jq -r '.intent_id')
TXID=$(echo "$INTENT" | jq -r '.txid')
echo "  Intent ID: $INTENT_ID"
echo "  TX ID: $TXID"
echo ""

# 3. Issue preconfirmation receipt
echo -e "${CYAN}[3/5] Issuing preconfirmation receipt...${NC}"
RECEIPT=$(curl -sf -X POST "$API/api/preconfirm" \
  -H "Content-Type: application/json" \
  -d "{\"intent_id\": \"$INTENT_ID\", \"valid_for_blocks\": 2, \"auto_broadcast\": true, \"simulate_noncompliance\": false}")
RECEIPT_ID=$(echo "$RECEIPT" | jq -r '.receipt_id')
RECEIPT_STATUS=$(echo "$RECEIPT" | jq -r '.status')
echo "  Receipt ID: $RECEIPT_ID"
echo "  Status: $RECEIPT_STATUS"
echo "  Commitment hash: $(echo "$RECEIPT" | jq -r '.commitment_hash')"
echo ""

# Save receipt to file for CLI verifier demo
echo "$RECEIPT" | jq '.' > /tmp/hashpledge_receipt_success.json
echo "  Receipt saved to /tmp/hashpledge_receipt_success.json"
echo ""

# 4. Mine blocks to confirm
echo -e "${CYAN}[4/5] Mining 1 block to confirm transaction...${NC}"
MINE=$(curl -sf -X POST "$API/api/chain/mine" \
  -H "Content-Type: application/json" \
  -d '{"blocks": 1}')
NEW_HEIGHT=$(echo "$MINE" | jq -r '.new_height')
echo "  New height: $NEW_HEIGHT"
echo ""

# Small delay
sleep 1

# 5. Verify receipt
echo -e "${CYAN}[5/5] Verifying receipt...${NC}"
VERIFY=$(curl -sf "$API/api/verify/receipt/$RECEIPT_ID")
VSTATUS=$(echo "$VERIFY" | jq -r '.verification_status')
SIG_VALID=$(echo "$VERIFY" | jq -r '.signature_valid')
HASH_VALID=$(echo "$VERIFY" | jq -r '.commitment_hash_valid')
REASONS=$(echo "$VERIFY" | jq -r '.reasons[]')
echo "  Verification status: $VSTATUS"
echo "  Signature valid: $SIG_VALID"
echo "  Hash valid: $HASH_VALID"
echo "  Reasons: $REASONS"
echo ""

# Check miners
echo -e "${CYAN}Miner ledger:${NC}"
curl -sf "$API/api/miners" | jq '.'
echo ""

echo -e "${BOLD}${GREEN}"
echo "=============================================="
echo "  SUCCESS SCENARIO COMPLETE: $VSTATUS"
echo "=============================================="
echo -e "${NC}"
