import { defineConfig } from '@playwright/test'
if (process.env.KW_E2E !== '1') throw new Error('请用 npm run e2e 创建独立测试库')
const baseURL = 'http://127.0.0.1:5219'
const mode = process.env.KW_E2E_BUILD === '1' ? 'preview' : ''
export default defineConfig({
  testDir: './tests',
  testMatch: /.*\.spec\.ts$/,
  timeout: 60000,
  expect: { timeout: 10000 },
  workers: 1,
  reporter: 'list',
  use: {
    baseURL,
    channel: process.env.PW_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined),
    headless: true,
    viewport: { width: 1440, height: 900 },
    locale: 'zh-CN',
    screenshot: 'only-on-failure',
  },
  webServer: {
    command: 'node node_modules/vite/bin/vite.js ' + mode + ' --port 5219 --strictPort',
    url: baseURL,
    reuseExistingServer: false,
    timeout: 60000,
  },
})
