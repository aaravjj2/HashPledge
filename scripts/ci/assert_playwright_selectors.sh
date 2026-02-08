#!/bin/bash
# Constitutional Enforcement: Playwright Selector Validation
#
# This script enforces the hard requirement that Playwright tests
# ONLY use data-testid selectors. All other selector methods are banned.
#
# Banned selectors:
#   - getByText
#   - getByRole
#   - getByLabel
#   - getByPlaceholder
#   - getByAltText
#   - getByTitle
#   - locator() with CSS selectors
#   - CSS selectors in general
#
# Allowed selectors:
#   - getByTestId ONLY
#
# Usage:
#   bash scripts/ci/assert_playwright_selectors.sh
#
# Exit codes:
#   0 = No banned selectors found (pass)
#   1 = Banned selectors found (hard fail)

set -euo pipefail

E2E_DIR="e2e/tests"
BANNED_PATTERNS=(
  "getByText"
  "getByRole"
  "getByLabel"
  "getByPlaceholder"
  "getByAltText"
  "getByTitle"
  # Note: locator() is allowed for data-testid extraction, but not for CSS/text
)

echo "🔍 Checking Playwright tests for banned selectors..."
echo "   Constitution: Only data-testid selectors allowed"
echo

violations=0
violations_list=()

for pattern in "${BANNED_PATTERNS[@]}"; do
  echo "   Scanning for: $pattern"
  
  # Search for pattern in test files
  if grep -rn "$pattern" "$E2E_DIR" --include="*.spec.ts" --include="*.spec.js" 2>/dev/null; then
    violations=$((violations + 1))
    violations_list+=("$pattern")
  fi
done

# Additional check: locator() with string literals that aren't data-testid attributes
echo "   Scanning for: locator() with non-testid selectors"
if grep -rn "locator(['\"]" "$E2E_DIR" --include="*.spec.ts" --include="*.spec.js" 2>/dev/null | grep -v "data-testid"; then
  violations=$((violations + 1))
  violations_list+=("locator() with CSS selector")
fi

echo

if [ $violations -eq 0 ]; then
  echo "✅ PASS: All Playwright tests use data-testid selectors only"
  echo "   Constitution compliant: Zero banned selectors found"
  exit 0
else
  echo "❌ FAIL: Found banned selector patterns in Playwright tests" >&2
  echo >&2
  echo "Constitutional violation: Playwright tests must use ONLY data-testid selectors" >&2
  echo >&2
  echo "Banned patterns found:" >&2
  for item in "${violations_list[@]}"; do
    echo "  - $item" >&2
  done
  echo >&2
  echo "Fix: Replace all selector methods with getByTestId()" >&2
  echo "  ❌ page.getByText('Submit')" >&2
  echo "  ✅ page.getByTestId('submit-btn')" >&2
  echo >&2
  echo "  ❌ page.getByRole('button', { name: 'Submit' })" >&2
  echo "  ✅ page.getByTestId('submit-btn')" >&2
  echo >&2
  exit 1
fi
