import { test, expect } from '@playwright/test'
import { material, screenshot, signup } from './helper'

test('手机宽度可到达所有模块，目录、正文与聊天互不挤压', async ({ page }) => {
  test.setTimeout(130000)
  await page.setViewportSize({ width: 390, height: 844 })
  await signup(page)
  const menu = page.getByRole('button', { name: '全部功能' })
  await menu.click()
  const pages = page.getByRole('navigation', { name: '全部页面' })
  await expect(pages.getByRole('link')).toHaveCount(10)
  await screenshot(page, 'mobile-pages')
  for (const name of ['复习资料', '知识图谱', '作业批改', '考试信息', '学习画像', '个人设置']) {
    if (!(await pages.isVisible())) await menu.click()
    await pages.getByRole('link', { name }).click()
    await expect(page.locator('main h1').first()).toBeVisible()
    await expect(page.locator('nav a.active')).toHaveAttribute('title', name)
    expect(await page.locator('main').evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(true)
  }
  await page.getByTitle('资料库', { exact: true }).click()
  await page.getByTestId('files').setInputFiles({
    name: '课程.md',
    mimeType: 'text/markdown',
    buffer: Buffer.from('# 图论\n\n广度优先搜索'),
  })
  await page.getByLabel('加入 AI 检索索引').uncheck()
  await page.getByText('确认上传').click()
  await expect(page.locator('.library-content').getByText('课程.md')).toBeVisible()
  await page.getByTitle('学习工作台').click()
  await page.getByTitle('切换目录').click()
  await expect(page.getByTitle('管理 课程.md')).toBeVisible()
  await page.locator('.tree-main').getByText('课程.md').click()
  await expect(page.locator('.md-reader')).toContainText('广度优先搜索')
  await expect(page.locator('.mobile-pane')).toHaveCount(0)
  await page.getByTitle('切换伴学助手').click()
  const box = page.getByLabel('向伴学助手提问')
  await box.fill('未发送的提问')
  await page.getByTitle('发送问题').click({ trial: true, timeout: 1800 })
  await screenshot(page, 'mobile-reader-chat')
  expect(await page.locator('.chat-pane').evaluate((el) => el.clientWidth)).toBeGreaterThan(350)
  await page.keyboard.press('Escape')
  await expect(page.locator('.mobile-pane')).toHaveCount(0)
  await page.getByTitle('切换伴学助手').click()
  await expect(box).toHaveValue('未发送的提问')
})

test('移出索引后要求重新选择检索范围，不会静默扩大至全库', async ({ page }) => {
  test.setTimeout(150000)
  await material(page)
  await page.locator('.library-content').getByTitle('进程同步.md', { exact: true }).click()
  await page.getByTitle('切换伴学助手').click()
  await page.getByRole('button', { name: '当前文档' }).click()
  await page.getByLabel('向伴学助手提问').fill('什么是死锁')
  await page.getByTitle('资料库', { exact: true }).click()
  await page.getByRole('switch').click()
  await expect(page.getByText('仅阅读')).toBeVisible()
  await page.getByTitle('学习工作台').click()
  await expect(page.getByText('原检索范围已不可用，请重新选择资料。')).toBeVisible()
  await expect(page.getByTitle('发送问题')).toBeDisabled()
  await page.getByLabel('检索范围').selectOption('')
  await expect(page.getByTitle('发送问题')).toBeEnabled()
})
