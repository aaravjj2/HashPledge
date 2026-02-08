# Constitutional Enforcement System

## Overview

HashPledge enforces a **zero-tolerance regime** for test quality and determinism. This is not aspirational - every requirement is **automated and enforced as a hard gate** in CI.

## The Constitution

### 1. Zero Skipped Tests ✅

**Rule**: ALL tests must run. No exceptions.

**Why**: Skipped tests hide bugs. If a test can't run in CI, fix the test or the environment, don't skip it.

**Enforcement**:
- `scripts/ci/assert_zero_skips.py` parses pytest JUnit XML and Playwright JSON outputs
- Fails hard (exit 1) if any skipped tests found
- Runs automatically in `enforce_constitution.sh`
- **Integration tests**: Use Dockerized bitcoind harness (`scripts/ci/with_test_bitcoind.sh`)

**How to comply**:
- Remove all `@pytest.mark.skip` decorators
- Remove all `test.skip()` calls in Playwright
- Use `scripts/ci/with_test_bitcoind.sh` for integration tests requiring bitcoind
- Never skip tests due to missing environment - Dockerize the environment instead

**Integration Tests - ALWAYS RUN**:
- `docker-compose.test.yml` provides dedicated bitcoind_test service (regtest, port 28443)
- `scripts/ci/with_test_bitcoind.sh` harness ensures bitcoind is running before tests
- `backend/tests/conftest.py` provides session fixtures for funded wallet
- Result: Integration tests NEVER skip, they ALWAYS have required environment

### 2. Zero Retries ✅

**Rule**: Playwright tests must have `retries: 0`.

**Why**: Retries hide flaky tests. If a test passes on retry, it's not reliable.

**Enforcement**:
- `scripts/ci/assert_zero_retries.sh` greps `playwright.config.ts`
- Validates `retries: 0` is explicitly set
- Fails hard if retries > 0 or not found

**How to comply**:
- Set `retries: 0` in `e2e/playwright.config.ts`
- Fix flaky tests by improving selectors and waits, don't mask with retries

### 3. Playwright Data-TestID Only ✅

**Rule**: Playwright tests must use ONLY `getByTestId()` selectors.

**Why**: Text-based selectors (`getByText`, `getByRole`) break when copy changes. Data-testid is stable and explicit.

**Banned selectors**:
- `getByText`
- `getByRole`
- `getByLabel`
- `getByPlaceholder`
- `getByAltText`
- `getByTitle`
- `locator()` with CSS selectors (except data-testid attributes)

**Enforcement**:
- `scripts/ci/assert_playwright_selectors.sh` greps for banned patterns
- Scans all `*.spec.ts` files in `e2e/tests/`
- Fails hard if any banned selector found

**How to comply**:
- Add `data-testid` to ALL interactive elements in React components
- Use `page.getByTestId('element-name')` exclusively
- For dynamic elements, use parameterized IDs: `data-testid={submit-btn-${id}}`

### 4. Playwright-Only Frontend Testing ✅

**Rule**: Frontend behavioral testing is done ONLY via Playwright (MCP wrapper). NO vitest/jest in CI/CD gates.

**Why**: 
- Duplicates effort (unit tests + integration tests)
- Unit tests often mock away real browser behavior
- Playwright provides comprehensive E2E coverage in real browser
- TypeScript compilation catches type errors
- Playwright tests prove actual user flows work

**Enforcement**:
- `scripts/ci/assert_no_vitest_in_gates.sh` scans gate scripts
- Fails if `run_all_tests.sh` or Makefile test targets reference vitest/jest
- Vitest may exist in package.json but MUST NOT be invoked by gates

**Frontend Testing Layers**:
1. **TypeScript Compilation**: `tsc --noEmit` (type checking)
2. **Playwright E2E**: `scripts/e2e/run_playwright_mcp.sh` (behavioral testing)

**How to comply**:
- Use `scripts/e2e/run_playwright_mcp.sh` for ALL frontend behavioral testing
- Remove vitest/jest from `scripts/ci/run_all_tests.sh`
- Keep TypeScript compilation as first gate layer
- Test real user interactions via Playwright, not mocked unit tests

### 5. Determinism Proven ✅

**Rule**: System must produce identical outputs for identical inputs.

**Why**: Non-deterministic systems are impossible to debug and verify. Cryptographic commitments require determinism.

**Enforcement**:
- `backend/tests/test_determinism.py` runs same scenario twice
- Compares canonical JSON hashes (SHA256)
- Fails hard if outputs differ
- `scripts/ci/assert_determinism.sh` runs test with `FIXED_NOW_UNIX` set

**How to comply**:
- Use `app.core.clock.now_unix()` for timestamps (respects `FIXED_NOW_UNIX`)
- Use RFC 6979 deterministic ECDSA (coincurve default)
- Avoid all sources of randomness (random.random(), uuid.uuid4(), etc.)
- Use deterministic seeds when randomness is unavoidable

### 6. E2E on Vite Preview Only ✅

**Rule**: Playwright E2E tests must run against `vite preview` (production build), NOT `vite dev`.

**Why**: Dev mode has HMR, different error handling, and non-deterministic timing. Tests should run against production builds.

**Enforcement**:
- `scripts/e2e/run_playwright_mcp.sh` runs `npm run build` then `npm run preview`
- Playwright connects to fixed port (4173)
- No manual enforcement script needed (build will fail if misconfigured)

**How to comply**:
- Use `scripts/e2e/run_playwright_mcp.sh` wrapper (don't run playwright directly)
- Never test against `vite dev`

## Enforcement Scripts

### `enforce_constitution.sh`

Master CI gate that runs all checks. This is the **single source of truth** for CI/CD.

```bash
bash scripts/ci/enforce_constitution.sh
```

Runs:
1. Zero retries check
2. Playwright selector validation
3. Zero skips check (pytest, vitest, playwright)
4. Determinism proof

Exit codes:
- `0`: All checks passed (green light for deploy)
- `1`: One or more checks failed (blocks merge)

### Individual Enforcement Scripts

| Script | Purpose | Usage |
|--------|---------|-------|
| `assert_zero_retries.sh` | Check Playwright config | `bash scripts/ci/assert_zero_retries.sh` |
| `assert_playwright_selectors.sh` | Validate selectors | `bash scripts/ci/assert_playwright_selectors.sh` |
| `assert_zero_skips.py` | Parse test outputs | `python scripts/ci/assert_zero_skips.py <framework> <json-file>` |
| `assert_determinism.sh` | Prove determinism | `bash scripts/ci/assert_determinism.sh` |

## Proof Pack System

Every milestone generates a **proof pack** - a timestamped snapshot proving constitutional compliance.

### Structure

```
artifacts/proof/<timestamp>-<milestone>/
├── MANIFEST.md          # Human-readable summary
├── manifest.json        # Machine-readable metadata
├── README.md            # Usage instructions
├── backend/
│   ├── test-results.json
│   └── coverage.xml
├── frontend/
│   ├── test-results.json
│   └── coverage/
├── e2e/
│   ├── screenshots/     # Named screenshots (01_app_loaded.png, etc.)
│   ├── videos/          # Test recordings
│   └── traces/          # Playwright traces
└── enforcement/
    ├── zero_skips_backend.log
    ├── zero_skips_e2e.log
    ├── zero_retries.log
    ├── playwright_selectors.log
    └── determinism.log
```

### Generation

```bash
make proof-pack MILESTONE=v1-baseline
```

Or directly:
```bash
bash scripts/proofpack/make_proofpack.sh v1-baseline
```

### Deterministic Settings

Proof packs run with:
- `FIXED_NOW_UNIX=1735689600` (2025-01-01 00:00:00 UTC)
- `SEED=42`

This ensures reproducibility: same inputs → same outputs → same proof pack.

### Use Cases

1. **CI/CD Artifacts**: Upload to GitHub Actions artifacts
2. **Release Documentation**: Include in GitHub releases
3. **Audit Trail**: Prove test quality at every milestone
4. **Reproducibility**: Anyone can regenerate with same env vars

## Makefile Targets

### Quick Reference

| Target | Description |
|--------|-------------|
| `make test-all` | Run all tests (backend + frontend + e2e) |
| `make test-determinism` | Prove determinism |
| `make enforce` | Run constitutional enforcement |
| `make proof-pack MILESTONE=<name>` | Generate proof pack |
| `make bootstrap` | Initialize git repo |
| `make install-e2e` | Install Playwright |

### Testing Workflow

```bash
# 1. Run all tests
make test-all

# 2. Run enforcement checks
make enforce

# 3. Generate proof pack
make proof-pack MILESTONE=v1-baseline

# 4. Review enforcement logs
cat artifacts/proof/<timestamp>-v1-baseline/enforcement/*.log
```

## Integration with CI/CD

### GitHub Actions Example

```yaml
name: Constitutional Enforcement

on: [push, pull_request]

jobs:
  enforce:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3
      
      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Setup Node
        uses: actions/setup-node@v3
        with:
          node-version: '18'
      
      - name: Install dependencies
        run: |
          pip install -r backend/requirements.txt
          cd frontend && npm install
          cd ../e2e && npm install
          npx playwright install --with-deps chromium
      
      - name: Run tests
        run: make test-all
      
      - name: Enforce constitution
        run: make enforce
      
      - name: Generate proof pack
        run: make proof-pack MILESTONE=${{ github.sha }}
      
      - name: Upload proof pack
        uses: actions/upload-artifact@v3
        with:
          name: proof-pack-${{ github.sha }}
          path: artifacts/proof/
```

## Development Guidelines

### Adding New Tests

1. **Never skip tests**: If it can't run in CI, fix it or remove it
2. **Add data-testid**: All new UI elements must have unique test IDs
3. **Use deterministic clock**: Import `now_unix()` from `app.core.clock`
4. **Avoid randomness**: Use fixed seeds or deterministic algorithms

### Fixing Violations

**Skipped tests**:
```python
# ❌ Bad
@pytest.mark.skip("bitcoind not available")
def test_bitcoin_integration():
    ...

# ✅ Good
def test_bitcoin_integration():
    # Use dockerized bitcoind or mock
    ...
```

**Flaky tests**:
```typescript
// ❌ Bad (hiding flakiness with retries)
// playwright.config.ts: retries: 3

// ✅ Good (fix the root cause)
// playwright.config.ts: retries: 0
await page.waitForTimeout(1000);  // Add explicit waits
```

**Brittle selectors**:
```typescript
// ❌ Bad
await page.getByText('Submit').click();
await page.getByRole('button', { name: 'Submit' }).click();

// ✅ Good
await page.getByTestId('submit-btn').click();
```

## Philosophy

This is not just "best practices" - this is **enforced discipline**.

- **Zero tolerance**: One violation blocks the entire pipeline
- **Automation**: No manual checks, no promises, only code
- **Transparency**: All enforcement scripts are open and auditable
- **Reproducibility**: Proof packs can be regenerated deterministically

The goal is not to make development harder - it's to make bugs **impossible to hide**.

## Questions?

- **"Why so strict?"** → Because flaky tests and skipped tests are technical debt that compounds
- **"Can I temporarily skip a test?"** → No. Fix it or remove it.
- **"What if a test is legitimately slow?"** → Run it, but consider optimization. Slow is fine, skipped is not.
- **"Can I use retries just this once?"** → No. Retries mask flakiness. Fix the test.

---

**Constitutional Enforcement: Zero Tolerance, Zero Exceptions**
