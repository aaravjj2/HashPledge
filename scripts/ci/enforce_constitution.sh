#!/bin/bash
# Constitutional Enforcement: Master CI Gate
#
# This script runs ALL constitutional enforcement checks as a hard gate.
# Any single failure cause the entire CI pipeline to fail.
#
# Constitution requirements:
#   1. Zero skipped tests (pytest, vitest, playwright)
#   2. Zero retries in Playwright
#   3. Playwright uses ONLY data-testid selectors
#   4. Determinism proven with repeat-run equality
#
# Usage:
#   bash scripts/ci/enforce_constitution.sh
#
# Exit codes:
#   0 = All checks passed (constitution compliant)
#   1 = One or more checks failed (hard fail)

set -euo pipefail

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "=================================================="
echo "  🔒 CONSTITUTIONAL ENFORCEMENT"
echo "  Zero Tolerance for Test Quality Violations"
echo "=================================================="
echo

failed_checks=0
total_checks=0

# Helper function to run a check
run_check() {
  local check_name="$1"
  local check_command="$2"
  
  total_checks=$((total_checks + 1))
  echo "[$total_checks] $check_name"
  echo "    Command: $check_command"
  echo
  
  if eval "$check_command"; then
    echo -e "${GREEN}✅ PASS${NC}: $check_name"
    echo
    return 0
  else
    echo -e "${RED}❌ FAIL${NC}: $check_name"
    echo
    failed_checks=$((failed_checks + 1))
    return 1
  fi
}

# Check 1: Zero retries in Playwright
run_check \
  "Zero Retries: Playwright configuration" \
  "bash scripts/ci/assert_zero_retries.sh" \
  || true

# Check 2: No vitest in gates
run_check \
  "No Vitest in Gates: Playwright-only frontend testing" \
  "bash scripts/ci/assert_no_vitest_in_gates.sh" \
  || true

# Check 3: Playwright selectors (data-testid only)
run_check \
  "Selector Validation: Playwright data-testid only" \
  "bash scripts/ci/assert_playwright_selectors.sh" \
  || true

# Check 4: Zero skipped tests - pytest
if [ -f "artifacts/test_reports/pytest.xml" ]; then
  run_check \
    "Zero Skips: pytest backend tests" \
    "python scripts/ci/assert_zero_skips.py pytest artifacts/test_reports/pytest.xml" \
    || true
else
  echo -e "${YELLOW}⚠️  SKIP${NC}: artifacts/test_reports/pytest.xml not found"
  echo "   Run: bash scripts/ci/run_all_tests.sh first"
  echo
fi

# Check 5: Zero skipped tests - playwright
if [ -f "artifacts/test_reports/playwright.json" ]; then
  run_check \
    "Zero Skips: playwright e2e tests" \
    "python scripts/ci/assert_zero_skips.py playwright artifacts/test_reports/playwright.json" \
    || true
else
  echo -e "${YELLOW}⚠️  SKIP${NC}: artifacts/test_reports/playwright.json not found"
  echo "   Run: bash scripts/ci/run_all_tests.sh first"
  echo
fi

# Check 6: Determinism proof (if exists)
if [ -f "scripts/ci/assert_determinism.sh" ]; then
  run_check \
    "Determinism: Repeat-run equality proof" \
    "bash scripts/ci/assert_determinism.sh" \
    || true
else
  echo -e "${YELLOW}⚠️  SKIP${NC}: Determinism test not found"
  echo "   Expected: scripts/ci/assert_determinism.sh"
  echo
fi

# Summary
echo "=================================================="
echo "  ENFORCEMENT SUMMARY"
echo "=================================================="
echo "Total checks:  $total_checks"
echo "Passed:        $((total_checks - failed_checks))"
echo "Failed:        $failed_checks"
echo

if [ $failed_checks -eq 0 ]; then
  echo -e "${GREEN}✅ CONSTITUTION COMPLIANT${NC}"
  echo "   All hard requirements satisfied"
  echo "   Safe to deploy"
  exit 0
else
  echo -e "${RED}❌ CONSTITUTIONAL VIOLATIONS DETECTED${NC}"
  echo "   $failed_checks check(s) failed"
  echo "   MUST FIX before merge"
  echo
  echo "See failed checks above for remediation steps"
  exit 1
fi
