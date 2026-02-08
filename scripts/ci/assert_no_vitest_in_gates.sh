#!/bin/bash
# Constitutional Enforcement: No Vitest in Gate Scripts
#
# This script enforces the constitutional requirement that frontend
# behavioral testing is done ONLY via Playwright (MCP wrapper).
#
# Vitest/Jest may exist in package.json for development use,
# but must NOT be invoked in CI/CD gate scripts.
#
# Usage:
#   bash scripts/ci/assert_no_vitest_in_gates.sh
#
# Exit codes:
#   0 = No vitest/jest found in gate scripts (pass)
#   1 = Vitest/jest found in gates (hard fail)

set -euo pipefail

echo "🔍 Checking for vitest/jest in gate scripts..."
echo "   Constitution: Frontend behavior tested ONLY via Playwright"
echo

violations=0
violations_list=()

# Check run_all_tests.sh
if [ -f "scripts/ci/run_all_tests.sh" ]; then
  echo "   Checking scripts/ci/run_all_tests.sh..."
  if grep -iE "vitest|jest|npm test" scripts/ci/run_all_tests.sh 2>/dev/null | grep -v "# NO vitest"; then
    violations=$((violations + 1))
    violations_list+=("run_all_tests.sh contains vitest/jest")
  fi
fi

# Check Makefile test targets
if [ -f "Makefile" ]; then
  echo "   Checking Makefile test targets..."
  # Look for test targets that reference vitest/jest (but not in comments)
  if grep -E "^test.*:|^ci.*:" Makefile | grep -v "^#" | xargs -I{} sh -c "grep -A5 '{}' Makefile | grep -iE 'vitest|jest' | grep -v '^#'" 2>/dev/null; then
    violations=$((violations + 1))
    violations_list+=("Makefile test targets contain vitest/jest")
  fi
fi

# Check enforce_constitution.sh
if [ -f "scripts/ci/enforce_constitution.sh" ]; then
  echo "   Checking scripts/ci/enforce_constitution.sh..."
  if grep -iE "vitest|jest" scripts/ci/enforce_constitution.sh 2>/dev/null | grep -v "^#"; then
    violations=$((violations + 1))
    violations_list+=("enforce_constitution.sh contains vitest/jest")
  fi
fi

echo

if [ $violations -eq 0 ]; then
  echo "✅ PASS: No vitest/jest in gate scripts"
  echo "   Constitution compliant: Frontend tested via Playwright only"
  exit 0
else
  echo "❌ FAIL: Found vitest/jest in gate scripts" >&2
  echo >&2
  echo "Constitutional violation: Frontend behavioral testing must use ONLY Playwright" >&2
  echo >&2
  echo "Violations found:" >&2
  for item in "${violations_list[@]}"; do
    echo "  - $item" >&2
  done
  echo >&2
  echo "Fix: Remove vitest/jest from CI/CD gate scripts" >&2
  echo "  ✅ Allowed: tsc --noEmit (type checking)" >&2
  echo "  ✅ Allowed: Playwright E2E tests (scripts/e2e/run_playwright_mcp.sh)" >&2
  echo "  ❌ Forbidden: vitest/jest in run_all_tests.sh or Makefile test targets" >&2
  echo >&2
  exit 1
fi
