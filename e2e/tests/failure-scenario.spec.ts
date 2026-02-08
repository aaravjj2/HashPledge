import { test, expect } from '../fixtures/diagnostics';

/**
 * E2E Test: Failure Scenario
 * 
 * This test demonstrates a violation path where:
 * 1. User creates a payment intent
 * 2. Sequencer issues a preconfirmation receipt
 * 3. Bitcoin network confirms a DIFFERENT transaction (not the committed one)
 * 4. Receipt verification fails with VIOLATED status
 * 
 * Constitutional compliance:
 * - Uses ONLY data-testid selectors (no getByText/getByRole)
 * - Runs against vite preview (built frontend)
 * - Captures named screenshots at key checkpoints
 * - Zero retries (enforced by playwright.config.ts)
 * - Deterministic execution (controlled via FIXED_NOW_UNIX if needed)
 */

test('failure scenario: receipt violated with wrong chain anchor', async ({ page }) => {
  // Step 1: Navigate to the app
  await page.goto('/');
  await expect(page.getByTestId('app-root')).toBeVisible();
  await page.screenshot({ path: 'e2e/screenshots/fail_01_app_loaded.png', fullPage: true });

  // Step 2: Mine initial blocks to generate bitcoin
  await page.getByTestId('mine-blocks-btn').click();
  await page.waitForTimeout(1000);
  
  const blockCount = await page.getByTestId('chain-blockcount').textContent();
  expect(parseInt(blockCount || '0')).toBeGreaterThan(0);
  await page.screenshot({ path: 'e2e/screenshots/fail_02_chain_ready.png', fullPage: true });
  
  // Get valid mining address from chain
  const miningAddr = await page.getByTestId('mining-address').textContent();

  // Step 3: Create a payment intent
  await page.getByTestId('intent-recipient-input').fill(miningAddr || '');
  await page.getByTestId('intent-amount-input').fill('30000');
  await page.getByTestId('create-intent-btn').click();
  await page.waitForTimeout(500);
  
  const intentList = await page.getByTestId('intent-list').textContent();
  expect(intentList).toContain(miningAddr?.slice(0, 20) || 'bcrt');
  await page.screenshot({ path: 'e2e/screenshots/fail_03_intent_created.png', fullPage: true });

  // Step 4: Issue a preconfirmation receipt with "forge" option
  // This simulates the sequencer committing to one transaction
  // but a different transaction appearing on the chain
  const intentId = await page.locator('[data-testid^="intent-item-"]').first().getAttribute('data-testid');
  const extractedIntentId = intentId?.replace('intent-item-', '') || '';
  
  // Enable "forge" mode to intentionally create a mismatch
  await page.getByTestId('issue-forge-checkbox').check();
  await page.screenshot({ path: 'e2e/screenshots/fail_04_forge_enabled.png', fullPage: true });
  
  await page.getByTestId(`issue-receipt-btn-${extractedIntentId}`).click();
  await page.waitForTimeout(500);
  
  // Verify receipt appears as PENDING
  await expect(page.getByTestId('receipt-list')).toContainText('PENDING');
  await page.screenshot({ path: 'e2e/screenshots/fail_05_receipt_issued.png', fullPage: true });

  // Step 5: Mine blocks (this will create a different transaction than committed)
  await page.getByTestId('mine-blocks-btn').click();
  await page.waitForTimeout(1000);
  await page.screenshot({ path: 'e2e/screenshots/fail_06_blocks_mined.png', fullPage: true });

  // Step 6: Verify the receipt (should detect violation)
  const receiptId = await page.locator('[data-testid^="receipt-item-"]').first().getAttribute('data-testid');
  const extractedReceiptId = receiptId?.replace('receipt-item-', '') || '';
  
  await page.getByTestId(`verify-receipt-btn-${extractedReceiptId}`).click();
  await page.waitForTimeout(500);
  
  // Check verification status shows VIOLATED
  await expect(page.getByTestId('verification-status')).toContainText('VIOLATED');
  await page.screenshot({ path: 'e2e/screenshots/fail_07_receipt_violated.png', fullPage: true });

  // Step 7: Check activity log contains violation warning
  await expect(page.getByTestId('log-list')).toContainText('VIOLATED');
  await page.screenshot({ path: 'e2e/screenshots/fail_08_final_violation.png', fullPage: true });

  // Step 8: Verify receipts panel shows the violation details
  await expect(page.getByTestId('verification-result')).toBeVisible();
  await page.screenshot({ path: 'e2e/screenshots/fail_09_verification_details.png', fullPage: true });
});
