// Browser tests against the Linux deployment (compose.prod.yaml) over HTTPS.
// Start it first:  docker compose -f compose.prod.yaml --env-file .env.prod up -d --wait
// Fake users:      sh deploy/seed-demo.sh   (SEED_PASSWORD=E2e-password-123 in the TEST stack)
// Run:             npx playwright test -c playwright.linux.config.ts
import { defineConfig, devices } from '@playwright/test'

const baseURL = process.env.E2E_BASE_URL ?? 'https://localhost:8443'

export default defineConfig({
  testDir: '.',
  testMatch: ['e2e/**/*.spec.ts', 'e2e-linux/**/*.spec.ts'],
  workers: 1,
  reporter: 'list',
  use: {
    baseURL,
    ignoreHTTPSErrors: true, // the test certificate is self-signed
    screenshot: 'only-on-failure',
  },
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
    // Microsoft Edge already installed on this PC (no download).
    { name: 'edge', use: { ...devices['Desktop Edge'], channel: 'msedge' } },
  ],
})
