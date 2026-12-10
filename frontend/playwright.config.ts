import { defineConfig, devices } from '@playwright/test'

/**
 * E2E do web Vite. O `vite preview` usa o proxy /api → API_PROXY_TARGET (vite.config.ts),
 * reproduzindo o mesmo-origem do Caddy em produção.
 * Pré-requisito: stack E2E no ar (docker-compose.e2e.yml + tests/e2e/seed.sh).
 */
const API_PROXY_TARGET = process.env.E2E_API_ORIGIN ?? 'http://localhost:18000'
const PORT = 4173

export default defineConfig({
  testDir: './e2e',
  timeout: 120_000,
  expect: { timeout: 30_000 },
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'playwright-report' }]],
  use: {
    baseURL: `http://localhost:${PORT}`,
    ...devices['Desktop Chrome'],
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  webServer: {
    command: `npm run build && API_PROXY_TARGET=${API_PROXY_TARGET} npx vite preview --port ${PORT} --strictPort`,
    url: `http://localhost:${PORT}`,
    timeout: 180_000,
    reuseExistingServer: !process.env.CI,
  },
})
