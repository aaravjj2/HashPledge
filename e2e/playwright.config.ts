import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: 0, // CONSTITUTION: zero retries
  workers: 1, // CONSTITUTION: sequential execution for determinism
  reporter: [
    ['html', { outputFolder: '../playwright-report' }],
    ['json', { outputFile: '../test-results/results.json' }],
    ['list'],
  ],
  use: {
    baseURL: 'http://localhost:4173',
    trace: 'on',
    video: 'on',
    screenshot: 'on',
  },
  outputDir: '../test-results',
  
  // No webServer - E2E stack harness brings up services externally
  projects: [
    {
      name: 'chromium',
      use: { ...devices['Desktop Chrome'] },
    },
  ],
});
