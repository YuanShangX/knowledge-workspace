import { expect, type Page } from '@playwright/test'
export const pwd = 'test-password-1'
export async function signup(page: Page) {
  const username = '测试' + Math.random().toString(36).slice(2)
  await page.goto('/register')
  await page.locator('[name=username]').fill(username)
  await page.locator('[name=password]').fill(pwd)
  await page.getByText('注册并设置目标').click()
  await expect(page.getByRole('heading', { name: '个人设置' })).toBeVisible()
  return username
}
export async function screenshot(page: Page, name: string) {
  if (process.env.PW_SHOTS)
    await page.screenshot({ path: '../.runtime/' + name + '.png', animations: 'disabled' })
}
export async function material(page: import('@playwright/test').Page) {
  await signup(page)
  await page.getByTitle('资料库', { exact: true }).click()
  await page.getByTestId('files').setInputFiles({
    name: '进程同步.md',
    mimeType: 'text/markdown',
    buffer: Buffer.from(
      '# 操作系统\n## 死锁\n死锁产生的必要条件是互斥、占有且等待、不可抢占、循环等待。预防死锁可以通过按序申请资源来打破循环等待。银行家算法是一种死锁避免方法。',
    ),
  })
  await page.getByText('确认上传').click()
  await expect(page.getByText('已就绪')).toBeVisible({ timeout: 90000 })
}
