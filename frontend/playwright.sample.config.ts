import { defineConfig } from '@playwright/test'

export default defineConfig({
  testMatch: 'sample-demo.spec.ts',
  use: {
    baseURL: 'http://127.0.0.1:4174',
    launchOptions: process.env.FINLIFE_CHROMIUM
      ? { executablePath: process.env.FINLIFE_CHROMIUM }
      : {},
  },
  webServer: {
    command: 'npm exec vite preview -- --host 127.0.0.1 --port 4174 --strictPort',
    url: 'http://127.0.0.1:4174',
  },
})
