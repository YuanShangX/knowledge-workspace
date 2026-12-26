import { test, expect } from '@playwright/test'
import { signup, screenshot } from './helper'
test('真实后台索引、混合检索、引用跳页', async ({ page }) => {
  test.setTimeout(160000)
  await signup(page)
  await page.getByTitle('资料库', { exact: true }).click()
  await page.getByTestId('files').setInputFiles(process.env.KW_TEST_PDF!)
  await page.getByText('确认上传').click()
  await expect(page.getByText('已就绪')).toBeVisible({ timeout: 95000 })
  await page.getByTitle('搜索正文').click()
  await page.getByPlaceholder('输入关键词或问题').fill('Hybrid Search')
  await page.getByRole('button', { name: '搜索', exact: true }).click()
  const hit = page.locator('.citation').first()
  await expect(hit).toContainText('第 2 页', { timeout: 40000 })
  await screenshot(page, 'retrieval')
  await hit.click()
  await expect(page.getByLabel('页码')).toHaveValue('2', { timeout: 25000 })
  await expect(page.locator('.textLayer')).toContainText('Hybrid')
})
