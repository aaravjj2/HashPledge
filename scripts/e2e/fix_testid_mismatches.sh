#!/usr/bin/env bash
# Fix E2E test testid mismatches
# This script updates all scenario test files to use the correct component testids

set -e

cd "$(dirname "$0")/../.."

echo "🔧 Fixing E2E test testid mismatches..."

# Define testid mappings: OLD_TESTID -> NEW_TESTID
declare -A TESTID_MAP=(
  ["intent-address-input"]="intent-recipient-input"
  ["log-output"]="log-list"
)

# Apply fixes to all scenario test files
for TEST_FILE in e2e/tests/*-scenario.spec.ts; do
  echo "  📝 Updating $(basename "$TEST_FILE")..."
  
  for OLD_ID in "${!TESTID_MAP[@]}"; do
    NEW_ID="${TESTID_MAP[$OLD_ID]}"
    
    if grep -q "$OLD_ID" "$TEST_FILE"; then
      sed -i "s/getByTestId('$OLD_ID')/getByTestId('$NEW_ID')/g" "$TEST_FILE"
      echo "    ✓ Replaced '$OLD_ID' → '$NEW_ID'"
    fi
  done
done

echo ""
echo "✅ TestID fixes applied!"
echo ""
echo "Next steps:"
echo "  1. Run: npm run typecheck (verify no TypeScript errors)"
echo "  2. Run:make test (verify all E2E tests pass)"
