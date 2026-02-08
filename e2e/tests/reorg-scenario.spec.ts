import { test, expect } from '../fixtures/diagnostics';

/**
 * E2E Test: Reorg Scenario (MILESTONE 2)
 * 
 * This test demonstrates anchor reorg detection where:
 * 1. Receipt issued anchored to block at height H
 * 2. Chain mines 2 blocks
 * 3. Anchor block is invalidated (reorg simulation)
 * 4. Receipt refresh detects anchor no longer in active chain
 * 5. Receipt marked ANCHOR_REORGED
 * 6. Bond released (not slashed) - neutral economics
 * 
 * Constitutional compliance:
 * - Uses ONLY data-testid selectors
 * - Captures named screenshots at key checkpoints
 * - Zero retries (enforced by playwright.config.ts)
 * - Deterministic execution
 */

test('reorg scenario: anchor invalidation detected and bond neutralized', async ({ page }) => {
  // Step 1: Navigate to the app
  await page.goto('/');
  await expect(page.getByTestId('app-root')).toBeVisible();
  await page.screenshot({ 
    path: 'artifacts/test_reports/reorg_01_app_loaded.png', 
    fullPage: true 
  });

  // Step 2: Initial mining to fund wallet
  await page.getByTestId('mine-blocks-btn').click();
  await page.waitForTimeout(1500);
  
  const initialBlockCount = await page.getByTestId('chain-blockcount').textContent();
  expect(parseInt(initialBlockCount || '0')).toBeGreaterThan(100);
  await page.screenshot({ 
    path: 'artifacts/test_reports/reorg_02_chain_funded.png', 
    fullPage: true 
  });

  // Step 3: Run reorg scenario (one-click demo button)
  await page.getByTestId('demo-reorg-btn').click();
  
  // Wait for scenario to complete
  await page.waitForTimeout(8000);
  await page.screenshot({ 
    path: 'artifacts/test_reports/reorg_03_scenario_running.png', 
    fullPage: true 
  });

  // Step 4: Verify log messages
  const logContent = await page.getByTestId('log-list').textContent();
  expect(logContent).toContain('REORG SCENARIO');
  expect(logContent).toContain('Invalidating anchor block');
  await page.screenshot({ 
    path: 'artifacts/test_reports/reorg_04_log_verified.png', 
    fullPage: true 
  });

  // Step 5: Load receipts and verify ANCHOR_REORGED status
  await page.getByTestId('load-receipts-btn').click();
  await page.waitForTimeout(1000);

  const receipts = page.getByTestId(/^receipt-row-/);
  const receiptCount = await receipts.count();
  expect(receiptCount).toBeGreaterThan(0);
  await page.screenshot({ 
    path: 'artifacts/test_reports/reorg_05_receipts_loaded.png', 
    fullPage: true 
  });

  // Find ANCHOR_REORGED receipt
  let reorgedReceiptFound = false;
  for (let i = 0; i < Math.min(receiptCount, 10); i++) {
    const row = receipts.nth(i);
    const statusBadge = row.locator('[data-testid$="-status"]');
    const status = await statusBadge.textContent();
    
    if (status === 'ANCHOR_REORGED') {
      reorgedReceiptFound = true;
      await row.click();
      await page.waitForTimeout(500);
      await page.screenshot({ 
        path: 'artifacts/test_reports/reorg_06_anchor_reorged_badge.png', 
        fullPage: true 
      });

      // Verify bond released (not slashed)
      const economicSection = page.getByTestId('receipt-economic');
      await expect(economicSection).toBeVisible();
      const bondReleased = await page.getByTestId('bond-released').textContent();
      expect(parseInt(bondReleased || '0')).toBeGreaterThan(0);
      const bondSlashed = await page.getByTestId('bond-slashed').textContent();
      expect(parseInt(bondSlashed || '0')).toBe(0);
      await page.screenshot({ 
        path: 'artifacts/test_reports/reorg_07_bond_released.png', 
        fullPage: true 
      });

      // Verify reorg evidence
      const proofsSection = page.getByTestId('receipt-proofs');
      await expect(proofsSection).toBeVisible();
      await page.screenshot({ 
        path: 'artifacts/test_reports/reorg_08_evidence_visible.png', 
        fullPage: true 
      });

      break;
    }
  }

  expect(reorgedReceiptFound).toBe(true);
  await page.screenshot({ 
    path: 'artifacts/test_reports/reorg_09_complete.png', 
    fullPage: true 
  });
});

test('reorg scenario determinism check', async ({ page }) => {
  /**
   * Determinism test: Run reorg scenario twice, verify identical outcomes.
   * Note: Full determinism requires backend restart between runs to reset chain state.
   * This test verifies UI behavior is consistent.
   */
  await page.goto('/');
  await page.getByTestId('mine-blocks-btn').click();
  await page.waitForTimeout(1500);

  // Run 1
  await page.getByTestId('demo-reorg-btn').click();
  await page.waitForTimeout(8000);
  const log1 = await page.getByTestId('log-list').textContent();

  // Clear log and run again
  await page.reload();
  await page.getByTestId('mine-blocks-btn').click();
  await page.waitForTimeout(1500);
  
  // Run 2
  await page.getByTestId('demo-reorg-btn').click();
  await page.waitForTimeout(8000);
  const log2 = await page.getByTestId('log-list').textContent();

  // Both runs should contain the same key messages
  const keyPhrases = ['REORG SCENARIO', 'Invalidating anchor block', 'Anchor reorg detected'];
  for (const phrase of keyPhrases) {
    expect(log1).toContain(phrase);
    expect(log2).toContain(phrase);
  }
});
