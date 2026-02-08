import { test, expect } from '../fixtures/diagnostics';

/**
 * E2E Test: Smoke Test
 * 
 * Quick sanity check that the app loads with all expected panels.
 * This test should run first and fastest to catch basic deployment issues.
 * 
 * Constitutional compliance:
 * - Uses ONLY data-testid selectors
 * - Runs against vite preview (built frontend)
 * - Zero retries (enforced by playwright.config.ts)
 */

test('smoke test: app loads with all panels visible', async ({ page }) => {
  // Wait for app root to be visible
  await page.getByTestId('app-root').waitFor({ state: 'visible' });
  
  // Verify all three main panels are present (they should render immediately with loading state)
  await expect(page.getByTestId('chain-panel')).toBeVisible();
  await expect(page.getByTestId('intent-panel')).toBeVisible();
  await expect(page.getByTestId('preconfirm-panel')).toBeVisible();
  
  // Verify log panel is present
  await expect(page.getByTestId('log-panel')).toBeVisible();
  
  // Verify demo buttons are present
  await expect(page.getByTestId('demo-success-btn')).toBeVisible();
  await expect(page.getByTestId('demo-failure-btn')).toBeVisible();
  await expect(page.getByTestId('demo-equivocation-btn')).toBeVisible();
  await expect(page.getByTestId('demo-reorg-btn')).toBeVisible();
  await expect(page.getByTestId('demo-capacity-btn')).toBeVisible();
  
  // Capture final screenshot
  await page.screenshot({ path: 'e2e/screenshots/smoke_test_complete.png', fullPage: true });
});

test('smoke test: demo buttons are clickable', async ({ page }) => {
  await page.getByTestId('app-root').waitFor({ state: 'visible' });
  // Click demo success button and verify log updates
  await page.getByTestId('demo-success-btn').click();
  await page.waitForTimeout(2000); // Demo scripts need time to run
  
  // Log should have activity
  await expect(page.getByTestId('log-list')).not.toContainText('No activity yet');
  
  // Clear log button should work
  await page.getByTestId('clear-log-btn').click();
  await expect(page.getByTestId('log-empty')).toContainText('No activity yet');
  
  await page.screenshot({ path: 'e2e/screenshots/demo_buttons_functional.png', fullPage: true });
});
