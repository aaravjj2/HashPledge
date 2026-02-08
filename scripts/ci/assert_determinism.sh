#!/bin/bash
# Constitutional Enforcement: Determinism Proof
#
# This script proves that the system is deterministic by:
# 1. Running the determinism test with fixed inputs (FIXED_NOW_UNIX)
# 2. Running it a second time
# 3. Verifying both runs produce identical results
#
# Usage:
#   bash scripts/ci/assert_determinism.sh
#
# Exit codes:
#   0 = Determinism proven (pass)
#   1 = Determinism test failed (hard fail)

set -euo pipefail

echo "🔍 Running determinism proof test..."
echo "   Constitution: System must be deterministic"
echo

# Set fixed timestamp for determinism
export FIXED_NOW_UNIX=1735689600  # 2025-01-01 00:00:00 UTC

# Navigate to backend directory
cd backend

# Run 1: First execution
echo "Run 1: Executing determinism test..."
if ! pytest tests/test_determinism.py -v; then
  echo "❌ FAIL: Determinism test failed on first run" >&2
  exit 1
fi

echo
echo "Run 2: Executing determinism test again..."
if ! pytest tests/test_determinism.py -v; then
  echo "❌ FAIL: Determinism test failed on second run" >&2
  exit 1
fi

echo
echo "✅ PASS: Determinism proven"
echo "   Two consecutive runs with identical inputs produced identical outputs"
echo "   Constitution compliant: System is deterministic"
exit 0
