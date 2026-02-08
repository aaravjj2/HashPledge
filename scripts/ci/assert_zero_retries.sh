#!/bin/bash
# Constitutional Enforcement: Zero Retries in Playwright
#
# This script enforces that Playwright configuration has retries set to 0.
# Retries hide flaky tests and violate determinism requirements.
#
# Usage:
#   bash scripts/ci/assert_zero_retries.sh
#
# Exit codes:
#   0 = retries: 0 found (pass)
#   1 = retries > 0 or not set to 0 (hard fail)

set -euo pipefail

CONFIG_FILE="e2e/playwright.config.ts"

echo "🔍 Checking Playwright configuration for retry settings..."
echo

if [ ! -f "$CONFIG_FILE" ]; then
  echo "❌ FAIL: Playwright config not found: $CONFIG_FILE" >&2
  exit 1
fi

# Check if retries is set to 0
if grep -q "retries:\s*0" "$CONFIG_FILE"; then
  echo "✅ PASS: Playwright retries set to 0"
  echo "   Constitution compliant: Zero retries enforced"
  exit 0
else
  echo "❌ FAIL: Playwright retries not set to 0" >&2
  echo >&2
  echo "Constitutional violation: Playwright must have retries: 0" >&2
  echo >&2
  echo "Current configuration:" >&2
  grep -n "retries" "$CONFIG_FILE" >&2 || echo "  retries setting not found" >&2
  echo >&2
  echo "Fix: Set retries: 0 in $CONFIG_FILE" >&2
  echo "  use: {" >&2
  echo "    retries: 0," >&2
  echo "  }" >&2
  echo >&2
  exit 1
fi
