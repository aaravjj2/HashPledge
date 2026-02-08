#!/bin/bash
# Self-contained E2E stack harness for Playwright MCP
#
# This script brings up a complete E2E environment with:
# - Dockerized regtest bitcoind (fresh, deterministic)
# - Backend API server (localhost:8000, fresh DB, deterministic env)
# - Vite preview for built frontend (fixed port 4173)
#
# Runs Playwright E2E tests via MCP wrapper, then tears everything down.
#
# Constitutional enforcement:
# - retries=0, workers=1, deterministic
# - Zero skipped tests
# - All services auto-started and auto-stopped
#
# Usage:
#   bash scripts/e2e/run_e2e_stack_and_playwright_mcp.sh
#
# Exit codes:
#   0 = All E2E tests passed
#   1 = Setup failure or test failure

set -euo pipefail

# Color codes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;36m'
NC='\033[0m' # No Color

# Get absolute path to project root
PROJECT_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$PROJECT_ROOT"

echo "=========================================="
echo "  🎭 E2E Stack Harness + Playwright MCP"
echo "=========================================="
echo

# Process IDs for cleanup
BITCOIND_CONTAINER=""
BACKEND_PID=""
VITE_PID=""

# Cleanup function
cleanup() {
  local exit_code=$?
  
  echo
  echo "=========================================="
  echo "  Tearing down E2E stack..."
  echo "=========================================="
  
  # Kill vite preview
  if [ -n "${VITE_PID:-}" ]; then
    echo "Stopping vite preview (PID: $VITE_PID)..."
    kill $VITE_PID 2>/dev/null || true
    wait $VITE_PID 2>/dev/null || true
    echo "✓ Vite preview stopped"
  fi
  
  # Kill backend
  if [ -n "${BACKEND_PID:-}" ]; then
    echo "Stopping backend (PID: $BACKEND_PID)..."
    kill $BACKEND_PID 2>/dev/null || true
    wait $BACKEND_PID 2>/dev/null || true
    echo "✓ Backend stopped"
  fi
  
  # Stop dockerized bitcoind
  if [ -f "docker-compose.test.yml" ]; then
    echo "Stopping dockerized bitcoind..."
    docker compose -f docker-compose.test.yml down -v &>/dev/null || true
    echo "✓ Bitcoind stopped"
  fi
  
  echo "✓ E2E stack teardown complete"
  echo
  
  exit $exit_code
}

trap cleanup EXIT INT TERM

# Step 1: Clean prior E2E artifacts
echo "Step 1/7: Cleaning prior E2E artifacts..."
rm -rf artifacts/e2e
mkdir -p artifacts/e2e/{logs,db,reports,test-results}
echo "✓ E2E artifacts cleaned"
echo

# Step 2: Start dockerized bitcoind (regtest)
echo "Step 2/7: Starting dockerized bitcoind (regtest)..."
docker compose -f docker-compose.test.yml down -v &>/dev/null || true
docker compose -f docker-compose.test.yml up -d --wait

# Wait for health
echo "Waiting for bitcoind to be healthy..."
for i in {1..30}; do
  if docker compose -f docker-compose.test.yml ps | grep -q "healthy"; then
    echo "✓ Bitcoind is healthy"
    break
  fi
  if [ $i -eq 30 ]; then
    echo -e "${RED}❌ Bitcoind failed to become healthy${NC}" >&2
    docker compose -f docker-compose.test.yml logs bitcoind_test > artifacts/e2e/logs/bitcoind_test.log
    exit 1
  fi
  sleep 1
done

# Get container name for logs
BITCOIND_CONTAINER=$(docker compose -f docker-compose.test.yml ps -q bitcoind_test)
echo "✓ Bitcoind started (container: ${BITCOIND_CONTAINER:0:12})"
echo

# Step 3: Start backend API server (localhost:8000)
echo "Step 3/7: Starting backend API server..."

# Kill any existing backend processes
pkill -f "uvicorn app.main:app" 2>/dev/null || true
sleep 1

# Remove old DB
rm -f artifacts/e2e/db/e2e.sqlite

# Ensure data directories exist
mkdir -p artifacts/e2e/db
mkdir -p artifacts/e2e/miner_keys

# Set deterministic environment
export BITCOIN_RPC_HOST="127.0.0.1"
export BITCOIN_RPC_PORT="28443"
export BITCOIN_RPC_USER="testuser"
export BITCOIN_RPC_PASSWORD="testpass"
export FIXED_NOW_UNIX="1735689600"
export SEED="42"
export DEMO_MODE="1"
export DATABASE_URL="sqlite:///$(pwd)/artifacts/e2e/db/e2e.sqlite"
export MINER_KEY_PATH="$(pwd)/artifacts/e2e/miner_keys"
export DEFAULT_BOND_CAPACITY="1000000"  # 1M sats for E2E tests (allows ~100 receipts)

# Start backend
cd backend
# Use python from virtualenv if available, otherwise system python 
if [ -f ../.venv/bin/python ]; then
  PYTHON_CMD="../.venv/bin/python"
else
  PYTHON_CMD="python"
fi
$PYTHON_CMD -m uvicorn app.main:app --host 127.0.0.1 --port 8000 > ../artifacts/e2e/logs/backend.log 2>&1 &
BACKEND_PID=$!
cd ..

echo "Backend started (PID: $BACKEND_PID)"

# Wait for backend health
echo "Waiting for backend to be ready..."
for i in {1..60}; do
  HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/api/health 2>/dev/null || echo "000")
  if [ "$HTTP_CODE" = "200" ]; then
    echo "✓ Backend is ready (http://localhost:8000)"
    break
  fi
  if [ $i -eq 60 ]; then
    echo -e "${RED}❌ Backend failed to start (HTTP code: $HTTP_CODE)${NC}" >&2
    echo "Backend logs:" >&2
    tail -50 artifacts/e2e/logs/backend.log >&2
    exit 1
  fi
  sleep 1
done

# Verify backend responds correctly
HEALTH_STATUS=$(curl -s http://localhost:8000/api/health | jq -r '.status' 2>/dev/null || echo "error")
if [ "$HEALTH_STATUS" != "ok" ]; then
  echo -e "${RED}❌ Backend health check failed${NC}" >&2
  curl -s http://localhost:8000/api/health || true
  exit 1
fi

echo "✓ Backend health check passed"
echo

# Step 4: Build frontend deterministically
echo "Step 4/7: Building frontend (production)..."
cd frontend

# Set E2E environment variables
export VITE_API_BASE_URL="http://127.0.0.1:8000"
export VITE_FIXED_NOW_UNIX="1735689600"
export VITE_E2E_MODE="1"
export VITE_E2E_MODE="1"

# Install deps only if needed
if [ ! -d "node_modules" ]; then
  echo "Installing frontend dependencies..."
  npm ci
fi

# Build
npm run build
echo "✓ Frontend built"
cd ..
echo

# Step 5: Start vite preview (port 4173, strictPort)
echo "Step 5/7: Starting vite preview..."
cd frontend
npm run preview -- --strictPort --port 4173 > ../artifacts/e2e/logs/preview.log 2>&1 &
VITE_PID=$!
cd ..
echo "Vite preview started (PID: $VITE_PID, port: 4173)"

# Wait for preview to be ready
echo "Waiting for vite preview to be ready..."
for i in {1..30}; do
  if curl -s http://localhost:4173 > /dev/null 2>&1; then
    echo "✓ Vite preview is ready (http://localhost:4173)"
    break
  fi
  if [ $i -eq 30 ]; then
    echo -e "${RED}❌ Vite preview failed to start${NC}" >&2
    tail -50 artifacts/e2e/logs/preview.log >&2
    exit 1
  fi
  sleep 1
done
echo

# Step 6: Install Playwright dependencies
echo "Step 6/7: Installing Playwright dependencies..."
cd e2e
if [ ! -d "node_modules" ]; then
  npm ci
  npx playwright install --with-deps chromium
  echo "✓ Playwright dependencies installed"
else
  echo "✓ Playwright dependencies already installed"
fi
cd ..
echo

# Step 7: Run Playwright E2E tests via MCP wrapper
echo "Step 7/7: Running Playwright E2E tests..."
echo "  Config: retries=0, workers=1, video/trace/screenshot=on"
echo "  Selectors: data-testid ONLY (constitutional enforcement)"
echo "  Base URL: http://localhost:4173"
echo

cd e2e

# Run Playwright with fixed base URL
if npx playwright test --config playwright.config.ts --reporter=html,json,list; then
  echo
  echo -e "${GREEN}✅ All Playwright tests passed${NC}"
  
  # Copy reports to E2E artifacts
  echo
  echo "Copying reports to artifacts/e2e/..."
  cp -r playwright-report ../artifacts/e2e/reports/ 2>/dev/null || mkdir -p ../artifacts/e2e/reports/playwright-report
  cp -r test-results ../artifacts/e2e/ 2>/dev/null || mkdir -p ../artifacts/e2e/test-results
  
  # Copy JSON report to standard location for enforcement checks
  if [ -f "test-results/results.json" ]; then
    mkdir -p ../artifacts/test_reports
    cp test-results/results.json ../artifacts/test_reports/playwright.json
    echo "✓ JSON report: artifacts/test_reports/playwright.json"
  fi
  
  echo "✓ HTML report: artifacts/e2e/reports/playwright-report/index.html"
  echo "✓ Test results: artifacts/e2e/test-results/"
  
  cd ..
  
  # Capture final logs before cleanup
  echo
  echo "Capturing final logs..."
  docker compose -f docker-compose.test.yml logs bitcoind > artifacts/e2e/logs/bitcoind_test.log 2>&1 || true
  echo "✓ Logs captured to artifacts/e2e/logs/"
  
  exit 0
else
  echo
  echo -e "${RED}❌ Playwright tests failed${NC}" >&2
  
  # Still copy reports for debugging
  cp -r playwright-report ../artifacts/e2e/reports/ 2>/dev/null || true
  cp -r test-results ../artifacts/e2e/ 2>/dev/null || true
  
  if [ -f "test-results/results.json" ]; then
    mkdir -p ../artifacts/test_reports
    cp test-results/results.json ../artifacts/test_reports/playwright.json
  fi
  
  echo "Review reports in artifacts/e2e/reports/" >&2
  
  cd ..
  
  # Capture final logs before cleanup
  docker compose -f docker-compose.test.yml logs bitcoind > artifacts/e2e/logs/bitcoind_test.log 2>&1 || true
  
  exit 1
fi
