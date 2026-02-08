import { test, expect } from '../fixtures/diagnostics';

/**
 * E2E Test: Success Scenario
 * 
 * This test demonstrates a happy path where:
 * 1. User mines blocks to generate bitcoin
 * 2. User creates a payment intent
 * 3. Sequencer issues a preconfirmation receipt
 * 4. Bitcoin network confirms the exact committed transaction
 * 5. Receipt verification succeeds with FULFILLED status
 * 
 * Constitutional compliance:
 * - Uses ONLY data-testid selectors (no getByText/getByRole)
 * - Runs against vite preview (built frontend)
 * - Captures named screenshots at key checkpoints
 * - Zero retries (enforced by playwright.config.ts)
 * - Deterministic execution (controlled via FIXED_NOW_UNIX if needed)
 */

test('success scenario: receipt fulfilled with correct chain anchor', async ({ page }) => {
  // Step 1: Navigate to the app
  await page.goto('/');
  await expect(page.getByTestId('app-root')).toBeVisible();
  await page.screenshot({ path: 'e2e/screenshots/01_app_loaded.png', fullPage: true });

  // Step 2: Mine initial blocks to generate bitcoin
  await page.getByTestId('mine-blocks-btn').click();
  await page.waitForTimeout(1000); // Wait for mining to complete
  
  // Verify chain panel shows blocks
  const blockCount = await page.getByTestId('chain-blockcount').textContent();
  expect(parseInt(blockCount || '0')).toBeGreaterThan(0);
  await page.screenshot({ path: 'e2e/screenshots/02_chain_ready.png', fullPage: true });
  
  // Get valid mining address from chain
  const miningAddr = await page.getByTestId('mining-address').textContent();

  // Step 3: Create a payment intent
  await page.getByTestId('intent-recipient-input').fill(miningAddr || '');
  await page.getByTestId('intent-amount-input').fill('50000');
  await page.getByTestId('create-intent-btn').click();
  await page.waitForTimeout(500);
  
  // Verify intent appears in the list
  const intentList = await page.getByTestId('intent-list').textContent();
  expect(intentList).toContain(miningAddr?.slice(0, 20) || 'bcrt');
  await page.screenshot({ path: 'e2e/screenshots/03_intent_created.png', fullPage: true });

  // Step 4: Issue a preconfirmation receipt
  // Get the intent ID from the first intent in the list
  const intentId = await page.locator('[data-testid^="intent-item-"]').first().getAttribute('data-testid');
  const extractedIntentId = intentId?.replace('intent-item-', '') || '';
  
  await page.getByTestId(`issue-receipt-btn-${extractedIntentId}`).click();
  await page.waitForTimeout(500);
  
  // Verify receipt appears in the receipt list
  await expect(page.getByTestId('receipt-list')).toContainText('PENDING');
  await page.screenshot({ path: 'e2e/screenshots/04_receipt_issued.png', fullPage: true });

  // Step 5: Mine blocks to fulfill the receipt
  // The app should automatically create the transaction that matches the commitment
  await page.getByTestId('mine-blocks-btn').click();
  await page.waitForTimeout(1000);
  await page.screenshot({ path: 'e2e/screenshots/05_blocks_mined.png', fullPage: true });

  // Step 6: Verify the receipt
  const receiptId = await page.locator('[data-testid^="receipt-item-"]').first().getAttribute('data-testid');
  const extractedReceiptId = receiptId?.replace('receipt-item-', '') || '';
  
  await page.getByTestId(`verify-receipt-btn-${extractedReceiptId}`).click();
  await page.waitForTimeout(500);
  
  // Check verification status
  await expect(page.getByTestId('verification-status')).toContainText('FULFILLED');
  await page.screenshot({ path: 'e2e/screenshots/06_receipt_fulfilled.png', fullPage: true });

  // Step 7: Check activity log contains success messages
  await expect(page.getByTestId('log-list')).toContainText('FULFILLED');
  await page.screenshot({ path: 'e2e/screenshots/07_final_success.png', fullPage: true });
});
