#!/bin/bash
# Playwright MCP Wrapper - The ONLY allowed frontend behavioral test entrypoint
#
# Constitutional enforcement:
# - Frontend behavior is tested ONLY via Playwright
# - NO vitest/jest in gate scripts
# - Runs against vite preview (production build)
# - retries=0, workers=1, deterministic
#
# This script:
# 1. Builds frontend (npm run build)
# 2. Starts vite preview on fixed port
# 3. Runs Playwright with strict configuration
# 4. Outputs JSON + HTML reports to artifacts/
#
# Usage:
#   bash scripts/e2e/run_playwright_mcp.sh
#
# Exit codes:
#   0 = All Playwright tests passed
#   1 = One or more tests failed

set -euo pipefail

# Color codes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "=================================================="
echo "  🎭 Playwright MCP Wrapper"
echo "  Frontend Behavioral Testing (ONLY)"
echo "=================================================="
echo

# Cleanup function
cleanup() {
  local exit_code=$?
  
  if [ -n "${VITE_PID:-}" ]; then
    echo
    echo "Stopping vite preview server (PID: $VITE_PID)..."
    kill $VITE_PID 2>/dev/null || true
    wait $VITE_PID 2>/dev/null || true
    echo "✓ Vite preview stopped"
  fi
  
  exit $exit_code
}

trap cleanup EXIT INT TERM

# Step 1: Install dependencies if needed
cd e2e
if [ ! -d "node_modules" ]; then
  echo "Installing Playwright dependencies..."
  npm ci
  npx playwright install --with-deps chromium
  echo "✓ Dependencies installed"
else
  echo "✓ Dependencies already installed"
fi
cd ..

# Step 2: Build frontend
echo
echo "Building frontend (production)..."
cd frontend
npm run build
echo "✓ Frontend built"
cd ..

# Step 3: Start vite preview server
echo
echo "Starting vite preview server..."
cd frontend
VITE_PORT=4173
npm run preview -- --strictPort --port $VITE_PORT > ../artifacts/test_logs/vite_preview.log 2>&1 &
VITE_PID=$!
echo "✓ Vite preview started (PID: $VITE_PID, port: $VITE_PORT)"
cd ..

# Wait for server to be ready
echo "Waiting for vite preview to be ready..."
for i in {1..30}; do
  if curl -s http://localhost:$VITE_PORT > /dev/null 2>&1; then
    echo "✓ Vite preview is ready"
    break
  fi
  if [ $i -eq 30 ]; then
    echo -e "${RED}❌ FAIL: Vite preview failed to start${NC}" >&2
    exit 1
  fi
  sleep 1
done

# Step 4: Run Playwright tests
echo
echo "Running Playwright E2E tests..."
echo "  Config: retries=0, workers=1, video/trace/screenshot=on"
echo "  Selectors: data-testid ONLY (constitutional enforcement)"
echo

cd e2e

if npx playwright test --reporter=html,json --output=../artifacts/playwright/test-results; then
  echo
  echo -e "${GREEN}✅ All Playwright tests passed${NC}"
  
  # Copy reports to artifacts
  echo
  echo "Copying reports to artifacts..."
  cp -r playwright-report ../artifacts/playwright/ 2>/dev/null || true
  cp -r test-results ../artifacts/playwright/ 2>/dev/null || true
  
  # Generate JSON report for enforcement checks
  if [ -f "test-results/results.json" ]; then
    cp test-results/results.json ../artifacts/test_reports/playwright.json
    echo "✓ JSON report: artifacts/test_reports/playwright.json"
  fi
  
  echo "✓ HTML report: artifacts/playwright/playwright-report/index.html"
  echo "✓ Test results: artifacts/playwright/test-results/"
  
  cd ..
  exit 0
else
  echo
  echo -e "${RED}❌ Playwright tests failed${NC}" >&2
  
  # Still copy reports for debugging
  cp -r playwright-report ../artifacts/playwright/ 2>/dev/null || true
  cp -r test-results ../artifacts/playwright/ 2>/dev/null || true
  
  if [ -f "test-results/results.json" ]; then
    cp test-results/results.json ../artifacts/test_reports/playwright.json
  fi
  
  echo "Review reports in artifacts/playwright/" >&2
  
  cd ..
  exit 1
fi
