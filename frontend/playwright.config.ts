import { defineConfig } from '@playwright/test'

export default defineConfig({
  testMatch: ['documents.spec.ts', 'screens.spec.ts', 'foundation.spec.ts', 'families.spec.ts', 'family-planning.spec.ts', 'inventory.spec.ts', 'calendar.spec.ts', 'forecast.spec.ts', 'guided-cash.spec.ts', 'retention.spec.ts'],
  use: {
    baseURL: 'http://127.0.0.1:8765',
    launchOptions: process.env.FINLIFE_CHROMIUM
      ? { executablePath: process.env.FINLIFE_CHROMIUM }
      : {},
  },
  webServer: {
    command: 'cd ../backend && .venv/bin/python ../frontend/tests/serve_foundation.py',
    env: { PYTHONPATH: '.' },
    url: 'http://127.0.0.1:8765/api/v1/health',
    timeout: 20000,
    reuseExistingServer: false,
  },
})
