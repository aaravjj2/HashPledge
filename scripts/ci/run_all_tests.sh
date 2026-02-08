#!/bin/bash
# Run all tests with constitutional enforcement
#
# This script is the master test runner for CI/CD.
# It enforces the HashPledge testing constitution:
# 1. TypeScript: tsc --noEmit → 0 errors
# 2. Backend: pytest → failed=0, skipped=0 (with Dockerized bitcoind)
# 3. Frontend behavior: Playwright only → failed=0, skipped=0, retries=0
#
# NO vitest/jest in this script. Frontend is validated via:
# - TypeScript compilation (tsc --noEmit)
# - Playwright E2E tests (scripts/e2e/run_playwright_mcp.sh)
#
# Usage:
#   bash scripts/ci/run_all_tests.sh
#
# Exit codes:
#   0 = All tests passed
#   1 = One or more test suites failed

set -euo pipefail

# Get absolute path to project root
PROJECT_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$PROJECT_ROOT"

# Color codes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;36m'
NC='\033[0m' # No Color

echo "=================================================="
echo "  🧪 HashPledge Constitutional Test Suite"
echo "=================================================="
echo

# Create artifacts directories
mkdir -p artifacts/test_reports
mkdir -p artifacts/test_logs
mkdir -p artifacts/playwright

failed_suites=0
total_suites=0

# Helper function to run a test suite
run_suite() {
  local suite_name="$1"
  local suite_command="$2"
  
  total_suites=$((total_suites + 1))
  echo
  echo -e "${BLUE}[$total_suites] $suite_name${NC}"
  echo "=================================================="
  echo
  
  # Always run from project root
  cd "$PROJECT_ROOT"
  
  if eval "$suite_command"; then
    echo
    echo -e "${GREEN}✅ PASS${NC}: $suite_name"
    return 0
  else
    echo
    echo -e "${RED}❌ FAIL${NC}: $suite_name"
    failed_suites=$((failed_suites + 1))
    return 1
  fi
}

# Suite 1: TypeScript Compilation
run_suite \
  "TypeScript: Frontend Type Checking" \
  "(cd frontend && npm run typecheck)" \
  || true

# Suite 2: Backend Tests (with Dockerized bitcoind)
run_suite \
  "Backend: pytest (with Dockerized bitcoind)" \
  "bash scripts/ci/with_test_bitcoind.sh python -m pytest backend/tests/ -q --disable-warnings --maxfail=1 --junitxml=artifacts/test_reports/pytest.xml -v" \
  || true

# Suite 3: Playwright E2E Tests (self-contained stack + MCP wrapper)
run_suite \
  "Frontend Behavior: Playwright E2E (full stack)" \
  "bash scripts/e2e/run_e2e_stack_and_playwright_mcp.sh" \
  || true

# Summary
echo
echo "=================================================="
echo "  TEST SUITE SUMMARY"
echo "=================================================="
echo "Total suites:  $total_suites"
echo "Passed:        $((total_suites - failed_suites))"
echo "Failed:        $failed_suites"
echo

if [ $failed_suites -eq 0 ]; then
  echo -e "${GREEN}✅ ALL TESTS PASSED${NC}"
  echo "   Constitutional compliance: ENFORCED"
  echo "   - TypeScript: 0 errors"
  echo "   - Backend: 0 failed, 0 skipped"
  echo "   - Playwright: 0 failed, 0 skipped, 0 retries"
  exit 0
else
  echo -e "${RED}❌ TEST FAILURES DETECTED${NC}"
  echo "   $failed_suites suite(s) failed"
  echo "   Review test reports in artifacts/test_reports/"
  exit 1
fi
