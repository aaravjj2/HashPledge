#!/bin/bash
# Test Harness: Dockerized Bitcoin Core (regtest)
#
# This script ensures integration tests always have a running bitcoind instance.
# No more skipped tests due to missing environment.
#
# Usage:
#   scripts/ci/with_test_bitcoind.sh pytest tests/test_integration.py
#   scripts/ci/with_test_bitcoind.sh python -m pytest -v
#
# Exit codes:
#   0 = Command succeeded
#   1 = Command failed or bitcoind failed to start

set -euo pipefail

# Color codes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "=================================================="
echo "  🐋 Test Harness: Dockerized bitcoind (regtest)"
echo "=================================================="
echo

# Ensure artifacts directories exist
mkdir -p artifacts/test_logs
mkdir -p artifacts/bitcoind-test-data

# Cleanup function to always stop bitcoind
cleanup() {
  local exit_code=$?
  echo
  echo "Cleaning up test bitcoind..."
  
  # Capture final logs
  docker compose -f docker-compose.test.yml logs bitcoind_test > artifacts/test_logs/bitcoind_test.log 2>&1 || true
  echo "✓ Logs saved to artifacts/test_logs/bitcoind_test.log"
  
  # Stop and remove containers
  docker compose -f docker-compose.test.yml down -v 2>/dev/null || true
  echo "✓ Test bitcoind stopped"
  
  exit $exit_code
}

trap cleanup EXIT INT TERM

# Start bitcoind
echo "Starting test bitcoind (regtest)..."
echo "  RPC Port: 28443"
echo "  RPC User: testuser"
echo "  RPC Pass: testpass"
echo

if ! docker compose -f docker-compose.test.yml up -d --wait; then
  echo -e "${RED}❌ FAIL: bitcoind failed to start${NC}" >&2
  exit 1
fi

echo -e "${GREEN}✓ bitcoind started and healthy${NC}"
echo

# Export environment variables for tests
export BITCOIND_RPC_URL="http://127.0.0.1:28443/"
export BITCOIND_RPC_USER="testuser"
export BITCOIND_RPC_PASS="testpass"
export BITCOIND_RPC_PORT="28443"
export BITCOIND_RPC="1"  # Flag to indicate RPC is available

echo "Environment variables set:"
echo "  BITCOIND_RPC_URL=$BITCOIND_RPC_URL"
echo "  BITCOIND_RPC_USER=$BITCOIND_RPC_USER"
echo "  BITCOIND_RPC_PORT=$BITCOIND_RPC_PORT"
echo

# Run the command passed as arguments
echo "Running command: $*"
echo "=================================================="
echo

if "$@"; then
  echo
  echo -e "${GREEN}✅ Command succeeded${NC}"
  exit 0
else
  echo
  echo -e "${RED}❌ Command failed${NC}" >&2
  exit 1
fi
