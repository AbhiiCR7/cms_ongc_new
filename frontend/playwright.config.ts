// Browser tests. They need the database: run "docker compose up -d --wait" first.
import { defineConfig, devices } from '@playwright/test'

const python =
  process.platform === 'win32' ? '.venv\\Scripts\\python.exe' : '.venv/bin/python'

export default defineConfig({
  testDir: './e2e',
  workers: 1,
  reporter: 'list',
  use: { baseURL: 'http://127.0.0.1:4174', screenshot: 'only-on-failure' },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command: `${python} -m scripts.e2e_server`,
      cwd: '../backend',
      url: 'http://127.0.0.1:8001/api/v1/health',
      reuseExistingServer: false,
      timeout: 120_000,
    },
    {
      // Tests the built files, the same ones that will be deployed.
      command: 'npm run build && npx vite preview --host 127.0.0.1 --port 4174 --strictPort',
      url: 'http://127.0.0.1:4174',
      env: { API_URL: 'http://127.0.0.1:8001' },
      reuseExistingServer: false,
      timeout: 120_000,
    },
  ],
})
