# HashPledge Testing Guide

This document describes HashPledge's testing architecture, which enforces **full constitutional compliance** with zero skipped tests, zero retries, and Playwright-only frontend testing.

---

## Testing Philosophy

### Core Principles

1. **All tests must run** — No skips, no exceptions
2. **Dockerize dependencies** — If a test needs bitcoind, use the test harness
3. **Frontend tested via Playwright ONLY** — No vitest/jest in CI gates
4. **Zero retries** — Fix flaky tests, don't mask them
5. **Data-testid selectors only** — Stable, explicit element targeting
6. **Production builds only** — E2E tests run against `vite preview`

### Test Layers

| Layer | Tool | Purpose | Gate Command |
|-------|------|---------|--------------|
| 1. Type Safety | TypeScript | Catch type errors | `cd frontend && npm run typecheck` |
| 2. Backend Unit | pytest | Test business logic | `pytest backend/tests/test_*.py` |
| 3. Backend Integration | pytest + Dockerized bitcoind | Test Bitcoin RPC | `scripts/ci/with_test_bitcoind.sh pytest` |
| 4. Frontend E2E | Playwright (MCP wrapper) | Test user flows | `scripts/e2e/run_playwright_mcp.sh` |

---

## Running Tests

### Quick Commands

```bash
# Run all test layers (master gate)
make test

# Individual layers
cd frontend && npm run typecheck                     # TypeScript only
pytest backend/tests/                                 # Backend tests (will skip integration if no bitcoind)
bash scripts/ci/with_test_bitcoind.sh pytest backend/tests/  # Backend with Dockerized bitcoind
bash scripts/e2e/run_playwright_mcp.sh                # Playwright E2E

# Constitutional enforcement gates
bash scripts/ci/enforce_constitution.sh
```

### Master Test Runner

`scripts/ci/run_all_tests.sh` orchestrates all test layers in constitutional order:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Suite 1: TypeScript Compilation
cd frontend && npm run typecheck

# Suite 2: Backend Tests with Dockerized bitcoind
bash scripts/ci/with_test_bitcoind.sh pytest backend/tests/ --junitxml=artifacts/test_reports/pytest.xml

# Suite 3: Frontend E2E Tests via Playwright MCP
bash scripts/e2e/run_playwright_mcp.sh
```

**Expected Output**:
```
TypeScript: 0 errors
pytest: collected 31 items, failed=0, skipped=0
Playwright: 6 passed, 6 total (failed=0, skipped=0, flaky=0)
```

---

## Integration Test Harness

### The Problem

Integration tests (`backend/tests/test_integration.py`) require Bitcoin Core RPC access. Previously, these tests were **skipped** in CI if bitcoind wasn't available, violating the constitution.

### The Solution: Dockerized Test Harness

#### 1. Test Bitcoin Service

`docker-compose.test.yml` provides an isolated test bitcoind:

```yaml
services:
  bitcoind_test:
    image: ruimarinho/bitcoin-core:24
    container_name: hashpledge_bitcoind_test
    ports:
      - "28443:18443"  # RPC port (regtest)
    environment:
      BITCOIN_NETWORK: regtest
      BITCOIN_RPC_USER: testuser
      BITCOIN_RPC_PASSWORD: testpass
    healthcheck:
      test: ["CMD", "bitcoin-cli", "-regtest", "-rpcuser=testuser", "-rpcpassword=testpass", "getblockchaininfo"]
      interval: 5s
      timeout: 10s
      retries: 5
```

**Key Features**:
- **Isolated**: Separate from demo bitcoind (port 18443 vs 28443)
- **Ephemeral**: No persistent volumes (clean state each run)
- **Health-checked**: Guarantees RPC is ready before tests run

#### 2. Test Harness Script

`scripts/ci/with_test_bitcoind.sh` manages lifecycle:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Start test bitcoind
docker compose -f docker-compose.test.yml up -d --wait

# Export environment variables
export BITCOIND_RPC_URL="http://localhost:28443"
export BITCOIND_RPC_USER="testuser"
export BITCOIND_RPC_PASS="testpass"
export BITCOIND_RPC_PORT="28443"

# Cleanup trap
function cleanup() {
  docker compose -f docker-compose.test.yml down
}
trap cleanup EXIT INT TERM

# Run command (e.g., pytest)
"$@"
```

**Usage**:
```bash
# Run integration tests with guaranteed bitcoind availability
bash scripts/ci/with_test_bitcoind.sh pytest backend/tests/test_integration.py
```

#### 3. Pytest Fixtures

`backend/tests/conftest.py` provides session-scoped fixtures:

```python
@pytest.fixture(scope="session")
def rpc() -> Generator[BitcoinRPC, None, None]:
    """Session-scoped RPC client (reads env vars)."""
    yield BitcoinRPC()

@pytest.fixture(scope="session")
def ensure_wallet_and_funds(rpc: BitcoinRPC) -> None:
    """Create/load wallet and mine 101 blocks (coinbase maturity)."""
    try:
        rpc.call("createwallet", ["hashpledge_test_wallet"])
    except Exception:
        rpc.call("loadwallet", ["hashpledge_test_wallet"])
    
    # Mine 101 blocks (coinbase transactions become spendable after 100 confirmations)
    rpc.call("generatetoaddress", [101, rpc.call("getnewaddress")])

@pytest.fixture(scope="function")
def funded_rpc(rpc: BitcoinRPC, ensure_wallet_and_funds) -> BitcoinRPC:
    """Function-scoped RPC client with funded wallet."""
    return rpc
```

**Usage in Tests**:
```python
def test_rpc_connection(funded_rpc: BitcoinRPC):
    """Test Bitcoin Core RPC connectivity."""
    info = funded_rpc.call("getblockchaininfo")
    assert "blocks" in info
    assert info["chain"] == "regtest"
```

### Result

**Before**: Integration tests skipped if bitcoind unavailable  
**After**: Integration tests ALWAYS run with Dockerized bitcoind

---

## Frontend Testing: Playwright MCP Wrapper

### The Problem

- Vitest/Jest unit tests duplicate effort and mock away real browser behavior
- TypeScript compilation catches type errors
- Playwright provides comprehensive E2E coverage in real browsers

### The Solution: Playwright-Only Testing

#### 1. MCP Wrapper Script

`scripts/e2e/run_playwright_mcp.sh` provides a complete test environment:

```bash
#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../.."
FRONTEND_DIR="frontend"
REPORT_DIR="artifacts/test_reports"

# Install dependencies if needed
cd "$FRONTEND_DIR"
if [ ! -d "node_modules" ]; then
  npm ci
fi

# Build production bundle
npm run build

# Start vite preview on port 4173 (background)
PORT=4173 npm run preview &
VITE_PID=$!

# Cleanup trap
function cleanup() {
  kill "$VITE_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

# Wait for server
sleep 3

# Run Playwright tests
cd ../e2e
npx playwright test \
  --reporter=html,json \
  --output="${REPORT_DIR}/playwright"

# Move reports
mv playwright-report "$REPORT_DIR/" || true
mv test-results "$REPORT_DIR/playwright-test-results" || true
```

**Key Features**:
- **Production builds**: Tests run against `vite preview`, not `vite dev`
- **Complete environment**: Handles build, server startup, cleanup
- **Multiple reporters**: HTML + JSON for parsing + screenshots

#### 2. Playwright Configuration

`e2e/playwright.config.ts`:

```typescript
export default defineConfig({
  testDir: './tests',
  fullyParallel: true,
  forbidOnly: !!process.env.CI,
  retries: 0,  // CONSTITUTIONAL REQUIREMENT
  workers: process.env.CI ? 1 : undefined,
  reporter: [
    ['html', { outputFolder: 'playwright-report' }],
    ['json', { outputFile: 'test-results.json' }]
  ],
  use: {
    baseURL: 'http://localhost:4173',  // vite preview port
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
  },
});
```

#### 3. Test Example

`e2e/tests/create_intent.spec.ts`:

```typescript
test('creates transaction intent', async ({ page }) => {
  await page.goto('/');
  
  // Use ONLY data-testid selectors
  await page.getByTestId('tx-hex-input').fill('0200000001...');
  await page.getByTestId('create-intent-button').click();
  
  // Wait for success indicator
  await page.getByTestId('intent-created-success').waitFor({ state: 'visible' });
  
  // Verify intent ID displayed
  const intentId = await page.getByTestId('intent-id').textContent();
  expect(intentId).toMatch(/^[0-9a-f]{64}$/);
});
```

### Constitutional Enforcement

`scripts/ci/assert_no_vitest_in_gates.sh` ensures no vitest/jest in CI gates:

```bash
#!/usr/bin/env bash
set -euo pipefail

GATE_SCRIPTS=(
  "scripts/ci/run_all_tests.sh"
  "Makefile"
  "scripts/ci/enforce_constitution.sh"
)

for script in "${GATE_SCRIPTS[@]}"; do
  if grep -E "(vitest|jest)" "$script" 2>/dev/null; then
    echo "ERROR: Found vitest/jest reference in gate script: $script"
    exit 1
  fi
done

echo "✅ No vitest/jest in CI gate scripts"
```

---

## Proof Pack Generation

### Purpose

Generate comprehensive evidence packages showing:
- All tests ran with zero skips/retries
- Integration tests ran against Dockerized bitcoind
- Playwright E2E tests ran against production builds

### Usage

```bash
make proof MILESTONE=integration-zero-skip
```

### Output Structure

```
artifacts/proofpacks/integration-zero-skip_20240118_143022/
├── MANIFEST.md                          # Summary with test results table
├── TOUR.webm                            # Screen recording
├── test_reports/
│   ├── pytest.xml                       # JUnit XML (backend tests)
│   ├── playwright-test-results.json     # Playwright JSON
│   └── playwright-report/               # HTML report
├── screenshots/                         # E2E screenshots
├── traces/                              # Playwright traces
├── logs/
│   ├── backend.log
│   ├── frontend.log
│   └── bitcoind_test.log                # Test harness bitcoind logs
└── source_snapshot/                     # Git diff + tree
```

### MANIFEST.md Example

```markdown
# Proof Pack: integration-zero-skip

**Generated**: 2024-01-18 14:30:22 UTC  
**Git Commit**: abc1234 (Clean working tree)

## Test Results Summary

| Suite | Total | Passed | Failed | Skipped | Flaky |
|-------|-------|--------|--------|---------|-------|
| pytest | 31 | 31 | 0 | 0 | - |
| Playwright | 6 | 6 | 0 | 0 | 0 |

✅ **Constitutional Compliance**: PASS  
- Zero skipped tests
- Zero retries
- Zero flaky tests

## Integration Harness Evidence

**Test Harness**: Dockerized Bitcoin Core (regtest)  
**Config**: `docker-compose.test.yml`  
**Service**: `bitcoind_test` on port 28443  
**Logs**: `logs/bitcoind_test.log`

All integration tests ran against isolated, ephemeral bitcoind instance.
```

---

## Troubleshooting

### Integration Tests Fail

**Symptom**: `test_integration.py` fails with connection errors

**Cause**: Test harness not running or health check failed

**Fix**:
```bash
# Check test harness status
docker compose -f docker-compose.test.yml ps

# View bitcoind logs
docker compose -f docker-compose.test.yml logs bitcoind_test

# Restart harness
docker compose -f docker-compose.test.yml down
bash scripts/ci/with_test_bitcoind.sh pytest backend/tests/test_integration.py
```

### Playwright Tests Timeout

**Symptom**: Tests fail with "Timeout waiting for element"

**Cause**: 
- Frontend build failed
- Vite preview didn't start
- Selector mismatch (wrong data-testid)

**Fix**:
```bash
# Verify frontend builds
cd frontend && npm run build

# Check vite preview
npm run preview  # Should start on port 4173

# Verify data-testid exists
grep -r "data-testid=\"your-element-id\"" src/
```

### Zero-Skip Assertion Fails

**Symptom**: `assert_zero_skips.py` reports skipped tests

**Cause**: Skipif decorators or .skip() calls in tests

**Fix**:
```bash
# Find skipped tests in pytest
grep -r "@pytest.mark.skip" backend/tests/

# Find skipped tests in Playwright
grep -r "test.skip()" e2e/tests/

# Remove skip decorators and fix tests
```

### No Vitest Assertion Fails

**Symptom**: `assert_no_vitest_in_gates.sh` reports vitest reference

**Cause**: Vitest command in CI gate script

**Fix**:
```bash
# Find vitest references
grep -r "vitest" scripts/ci/run_all_tests.sh Makefile

# Remove vitest from gates (keep only in package.json for dev)
```

---

## Development Workflow

### Adding New Tests

#### Backend Test

```python
# backend/tests/test_my_feature.py
import pytest
from app.bitcoin.rpc import BitcoinRPC

def test_my_feature(funded_rpc: BitcoinRPC):
    """Test description."""
    result = funded_rpc.call("getblockchaininfo")
    assert result["blocks"] >= 101  # Funded wallet ensures 101 blocks
```

Run:
```bash
bash scripts/ci/with_test_bitcoind.sh pytest backend/tests/test_my_feature.py
```

#### Frontend E2E Test

```typescript
// e2e/tests/my_feature.spec.ts
import { test, expect } from '@playwright/test';

test('my feature works', async ({ page }) => {
  await page.goto('/');
  
  // Add data-testid to component first!
  await page.getByTestId('my-feature-button').click();
  
  // Verify outcome
  await expect(page.getByTestId('success-message')).toBeVisible();
});
```

Run:
```bash
bash scripts/e2e/run_playwright_mcp.sh
```

### Pre-Commit Checklist

- [ ] All tests pass: `make test`
- [ ] Constitutional gates pass: `bash scripts/ci/enforce_constitution.sh`
- [ ] No skipped tests: `bash scripts/ci/assert_zero_skips.py`
- [ ] No vitest in gates: `bash scripts/ci/assert_no_vitest_in_gates.sh`
- [ ] Playwright uses only data-testid: `bash scripts/ci/assert_playwright_selectors.sh`
- [ ] Linting passes: `make lint`

---

## CI/CD Integration

### GitHub Actions Example

```yaml
name: Test

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Set up Node.js
        uses: actions/setup-node@v3
        with:
          node-version: '18'
      
      - name: Install dependencies
        run: |
          pip install -r backend/requirements.txt
          cd frontend && npm ci
      
      - name: Run all tests
        run: bash scripts/ci/run_all_tests.sh
      
      - name: Enforce constitution
        run: bash scripts/ci/enforce_constitution.sh
      
      - name: Upload test reports
        if: always()
        uses: actions/upload-artifact@v3
        with:
          name: test-reports
          path: artifacts/test_reports/
```

---

## Summary

HashPledge's testing architecture enforces **full constitutional compliance**:

✅ **Zero skipped tests** — Dockerized dependencies ensure all tests run  
✅ **Zero retries** — Flaky tests are fixed, not masked  
✅ **Playwright-only frontend testing** — No vitest/jest in CI gates  
✅ **Data-testid selectors only** — Stable, explicit element targeting  
✅ **Production builds only** — E2E tests run against vite preview  
✅ **Comprehensive proof packs** — Evidence of test execution with harness logs

**Next Steps**:
- Read [CONSTITUTIONAL_ENFORCEMENT.md](CONSTITUTIONAL_ENFORCEMENT.md) for enforcement details
- Run `make test` to verify all layers
- Run `make proof MILESTONE=my-feature` to generate proof pack
