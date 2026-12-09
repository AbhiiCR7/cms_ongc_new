// Day 10: the same browser tests, run the way the office PC runs SmartDesk:
// the backend serves the built website itself, on ONE HTTPS address, with secure cookies
// (no Vite server in between). Run: npm run e2e:release   (database must be running)
import { defineConfig, devices } from '@playwright/test'

const python =
  process.platform === 'win32' ? '.venv\\Scripts\\python.exe' : '.venv/bin/python'
const web = 'https://127.0.0.1:8444'

export default defineConfig({
  testDir: './e2e',
  workers: 1,
  reporter: 'list',
  // The throwaway test certificate is not trusted by the browser; the office uses IT's.
  use: { baseURL: web, screenshot: 'only-on-failure', ignoreHTTPSErrors: true },
  projects: [{ name: 'chromium-release', use: { ...devices['Desktop Chrome'] } }],
  webServer: {
    command: `npm run build --prefix ../frontend && ${python} -m scripts.e2e_server`,
    cwd: '../backend',
    url: `${web}/api/v1/health`,
    ignoreHTTPSErrors: true,
    env: { E2E_RELEASE: '1' },
    reuseExistingServer: false,
    timeout: 180_000,
  },
})
