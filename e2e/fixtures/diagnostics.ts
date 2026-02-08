import { test as base, expect } from '@playwright/test';
import * as fs from 'fs';
import * as path from 'path';

/**
 * Diagnostic fixtures for Playwright E2E tests.
 * 
 * Captures comprehensive state before tests run to debug UI rendering issues.
 */

const DIAGNOSTICS_DIR = path.join(process.cwd(), 'artifacts/e2e/diagnostics');

export const test = base.extend({
  page: async ({ page }, use) => {
    // Ensure diagnostics directory exists
    fs.mkdirSync(DIAGNOSTICS_DIR, { recursive: true });

    // Set up console log capture
    const consoleLogs: string[] = [];
    page.on('console', (msg) => {
      consoleLogs.push(`[${msg.type()}] ${msg.text()}`);
    });

    // Set up network failure capture
    const networkFailures: any[] = [];
    page.on('requestfailed', (request) => {
      networkFailures.push({
        url: request.url(),
        method: request.method(),
        failure: request.failure()?.errorText || 'unknown',
      });
    });

    // Navigate and wait for complete load
    const testName = test.info().title.replace(/[^a-z0-9]/gi, '_');
    await page.goto('/');
    
    // Wait for document ready state
    await page.waitForLoadState('domcontentloaded');
    await page.waitForLoadState('networkidle', { timeout: 10000 }).catch(() => {
      console.log('Network did not become idle within 10s, continuing...');
    });

    // Capture initial diagnostics
    try {
      // Full page HTML
      const html = await page.content();
      fs.writeFileSync(
        path.join(DIAGNOSTICS_DIR, `${testName}_page.html`),
        html,
        'utf-8'
      );

      // Initial screenshot
      await page.screenshot({
        path: path.join(DIAGNOSTICS_DIR, `${testName}_initial.png`),
        fullPage: true,
      });

      // Console logs
      fs.writeFileSync(
        path.join(DIAGNOSTICS_DIR, `${testName}_console.log`),
        consoleLogs.join('\n'),
        'utf-8'
      );

      // Network failures
      fs.writeFileSync(
        path.join(DIAGNOSTICS_DIR, `${testName}_network_failures.json`),
        JSON.stringify(networkFailures, null, 2),
        'utf-8'
      );
    } catch (e) {
      console.error('Failed to capture diagnostics:', e);
    }

    // Use the page in the actual test
    await use(page);

    // Cleanup/teardown (if needed)
  },
});

export { expect };
