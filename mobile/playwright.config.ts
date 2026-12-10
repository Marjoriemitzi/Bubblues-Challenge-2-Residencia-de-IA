import { defineConfig, devices } from '@playwright/test'

/**
 * E2E do app Expo rodando via react-native-web (mesmas telas do Expo Go).
 * Pré-requisito: stack E2E no ar (docker-compose.e2e.yml + tests/e2e/seed.sh).
 *   E2E_API_URL   API usada no bundle (padrão http://localhost:18000/api)
 */
const API_URL = process.env.E2E_API_URL ?? 'http://localhost:18000/api'
const PORT = 8081

export default defineConfig({
  testDir: './e2e',
  timeout: 120_000,
  expect: { timeout: 30_000 },
  fullyParallel: false,
  retries: process.env.CI ? 1 : 0,
  reporter: [['list'], ['html', { open: 'never', outputFolder: 'playwright-report' }]],
  use: {
    baseURL: `http://localhost:${PORT}`,
    ...devices['Pixel 7'],
    geolocation: { latitude: -15.82, longitude: -47.9 },
    permissions: ['geolocation'],
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  webServer: {
    // Bundle estático (igual ao de produção) servido com fallback de SPA.
    command: `EXPO_PUBLIC_API_BASE_URL=${API_URL} npx expo export --platform web --output-dir dist-e2e && npx serve -s dist-e2e -l ${PORT}`,
    url: `http://localhost:${PORT}`,
    timeout: 300_000,
    reuseExistingServer: !process.env.CI,
  },
})
