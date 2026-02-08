#!/usr/bin/env bash
# HashPledge Demo — Failure Scenario
# Creates intent → preconfirms with simulated noncompliance → mines past expiry → verifies VIOLATED
set -euo pipefail

API="http://localhost:8000"
BOLD='\033[1m'
RED='\033[0;31m'
YELLOW='\033[0;33m'
CYAN='\033[0;36m'
NC='\033[0m'

echo -e "${BOLD}${RED}"
echo "=============================================="
echo "  HashPledge — FAILURE SCENARIO"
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
  -d "{\"recipient_address\": \"$MINING_ADDR\", \"amount_sats\": 30000}")
INTENT_ID=$(echo "$INTENT" | jq -r '.intent_id')
TXID=$(echo "$INTENT" | jq -r '.txid')
echo "  Intent ID: $INTENT_ID"
echo "  TX ID: $TXID"
echo ""

# 3. Issue preconfirmation receipt WITH noncompliance simulation
echo -e "${CYAN}[3/5] Issuing receipt (simulate_noncompliance=true)...${NC}"
RECEIPT=$(curl -sf -X POST "$API/api/preconfirm" \
  -H "Content-Type: application/json" \
  -d "{\"intent_id\": \"$INTENT_ID\", \"valid_for_blocks\": 2, \"auto_broadcast\": true, \"simulate_noncompliance\": true}")
RECEIPT_ID=$(echo "$RECEIPT" | jq -r '.receipt_id')
RECEIPT_STATUS=$(echo "$RECEIPT" | jq -r '.status')
VALID_UNTIL=$(echo "$RECEIPT" | jq -r '.message_fields.valid_until_height')
echo "  Receipt ID: $RECEIPT_ID"
echo "  Status: $RECEIPT_STATUS"
echo "  Valid until height: $VALID_UNTIL"
echo "  Policy flags: $(echo "$RECEIPT" | jq -r '.message_fields.policy_flags')"
echo "  NOTE: Transaction was NOT broadcast (noncompliance simulated)"
echo ""

# Save receipt
echo "$RECEIPT" | jq '.' > /tmp/hashpledge_receipt_failure.json
echo "  Receipt saved to /tmp/hashpledge_receipt_failure.json"
echo ""

# 4. Mine blocks PAST expiry
echo -e "${CYAN}[4/5] Mining 3 blocks past validity window...${NC}"
MINE=$(curl -sf -X POST "$API/api/chain/mine" \
  -H "Content-Type: application/json" \
  -d '{"blocks": 3}')
NEW_HEIGHT=$(echo "$MINE" | jq -r '.new_height')
echo "  New height: $NEW_HEIGHT (validity expired at $VALID_UNTIL)"
echo ""

# Small delay
sleep 1

# 5. Verify receipt — should be VIOLATED
echo -e "${CYAN}[5/5] Verifying receipt...${NC}"
VERIFY=$(curl -sf "$API/api/verify/receipt/$RECEIPT_ID")
VSTATUS=$(echo "$VERIFY" | jq -r '.verification_status')
SIG_VALID=$(echo "$VERIFY" | jq -r '.signature_valid')
HASH_VALID=$(echo "$VERIFY" | jq -r '.commitment_hash_valid')
REASONS=$(echo "$VERIFY" | jq -r '.reasons[]')
BOND_SLASHED=$(echo "$VERIFY" | jq -r '.economic.bond_slashed')
echo "  Verification status: $VSTATUS"
echo "  Signature valid: $SIG_VALID"
echo "  Hash valid: $HASH_VALID"
echo "  Reasons: $REASONS"
echo "  Bond slashed: $BOND_SLASHED sats"
echo ""

# Check miners — bond should be slashed
echo -e "${CYAN}Miner ledger (post-slashing):${NC}"
curl -sf "$API/api/miners" | jq '.'
echo ""

echo -e "${BOLD}${RED}"
echo "=============================================="
echo "  FAILURE SCENARIO COMPLETE: $VSTATUS"
echo "  Miner bond slashed: $BOND_SLASHED sats"
echo "=============================================="
echo -e "${NC}"
