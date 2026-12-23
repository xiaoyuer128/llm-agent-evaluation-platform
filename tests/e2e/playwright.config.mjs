import { createRequire } from 'node:module'
import { fileURLToPath } from 'node:url'

const require = createRequire(new URL('../../frontend/package.json', import.meta.url))
const { defineConfig } = require('@playwright/test')

if (!process.env.E2E_PRIMARY || !process.env.E2E_PASSWORD) {
  throw new Error('Run npm run e2e to create the isolated PostgreSQL schema first.')
}

export default defineConfig({
  testDir: '.',
  testMatch: '*.spec.mjs',
  outputDir: '../../.pytest_cache/e2e',
  workers: 1,
  reporter: 'list',
  use: { baseURL: 'http://127.0.0.1:5174', browserName: 'chromium', trace: 'off' },
  webServer: {
    command: 'npm run dev -- --host 127.0.0.1 --port 5174 --strictPort',
    cwd: fileURLToPath(new URL('../../frontend/', import.meta.url)),
    env: { API_TARGET: 'http://127.0.0.1:8013', E2E_PASSWORD: '' },
    url: 'http://127.0.0.1:5174',
    reuseExistingServer: false,
  },
})
