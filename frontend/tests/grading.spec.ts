import { test, expect, type Page } from '@playwright/test'
import { signup, screenshot } from './helper'

async function worksheet(page: Page) {
  const png = await page.evaluate(() => {
    const canvas = document.createElement('canvas')
    canvas.width = 1080
    canvas.height = 780
    const ctx = canvas.getContext('2d')!
    ctx.fillStyle = 'white'
    ctx.fillRect(0, 0, 1080, 780)
    ctx.fillStyle = '#172830'
    ctx.font = 'bold 42px sans-serif'
    ctx.fillText('Math   /   Addition', 100, 100)
    ctx.font = '54px sans-serif'
    for (const [y, label, answer] of [
      [260, '1.    17 + 25 =', '49'],
      [470, '2.    13 + 18 =', '31'],
    ] as const) {
      ctx.fillStyle = '#172830'
      ctx.fillText(label, 100, y)
      ctx.fillStyle = '#2152a0'
      ctx.fillText(answer, 470, y)
    }
    return canvas.toDataURL('image/png').split(',')[1]
  })
  return { name: '计算练习.png', mimeType: 'image/png', buffer: Buffer.from(png, 'base64') }
}

test('作业格式校验与空状态', async ({ page }) => {
  await signup(page)
  await page.getByTitle('作业批改').click()
  await expect(page.getByText('还没有批改记录')).toBeVisible()
  await page.getByText('上传作业', { exact: true }).click()
  await page
    .getByTestId('homework')
    .setInputFiles({ name: '错误.png', mimeType: 'image/png', buffer: Buffer.from('bad') })
  await page.getByText('开始批改').click()
  await expect(page.getByRole('alert')).toContainText('图片损坏')
  await page.keyboard.press('Escape')
  await page.reload()
  await expect(page.getByText('还没有批改记录')).toBeVisible()
})

test('视觉模型实测 · 原图圈错、点选解析、人工复核与导入', async ({ page }) => {
  test.skip(!process.env.KW_LIVE_AI, '需要真实视觉模型')
  test.setTimeout(420000)
  const button = (name: string) => page.getByRole('button', { name, exact: true })
  await signup(page)
  await page.getByTitle('知识图谱').click()
  await button('新建知识点').click()
  await page.getByLabel('知识点名称').fill('整数加法')
  await button('保存知识点').click()
  await page.getByText('围绕这个知识点出题').waitFor()
  await page.getByTitle('作业批改').click()
  await button('上传作业').click()
  await page.getByTestId('homework').setInputFiles(await worksheet(page))
  await page.getByLabel('学科（选填）').fill('数学')
  await button('开始批改').click()
  await expect(page.locator('.page-image img')).toBeVisible()
  await expect(page.getByText('批改报告')).toBeVisible({ timeout: 360000 })
  await expect(page.getByText('共 2 题 · 失分 1 题')).toBeVisible()
  const marks = page.locator('.normalized-layer > g')
  await expect(marks).toHaveCount(2)
  await marks.last().click()
  await expect(page.locator('.explanation h3')).toContainText('正确')
  await marks.first().click()
  await expect(page.locator('.explanation')).toContainText('42')
  await screenshot(page, 'grading')
  await page.getByTitle('放大', { exact: true }).click()
  await expect(page.getByText('120%')).toBeVisible()
  await page.getByTitle('隐藏批注').click()
  await expect(marks).toHaveCount(0)
  await page.getByTitle('显示批注').click()
  await expect(marks).toHaveCount(2)
  await button('复核与关联').click()
  await page.getByRole('dialog').getByLabel('知识点').selectOption({ index: 1 })
  await button('确认复核').click()
  await expect(page.getByText('复核结果已保存')).toBeVisible()
  await button('导入错题本').click()
  await button('确认导入 1 道').click()
  await page.getByText('查看错题本').click()
  await expect(page.locator('.wrong-entry')).toHaveCount(1)
  await page.locator('.wrong-entry summary').click()
  await expect(page.locator('.wrong-entry')).toContainText('42')
  await page.getByText('查看原作业').click()
  await expect(page.getByText('已加入错题本')).toBeVisible()
  await page.getByTitle('知识图谱').click()
  await expect(page.getByText(/累计作答 1 次 · 错误 1 次/)).toBeVisible()
})

test('真实模型 · 批量多页 PDF 与照片不串页', async ({ page }) => {
  test.skip(!process.env.KW_LIVE_AI, '需要真实视觉模型')
  test.setTimeout(600000)
  await signup(page)
  await page.getByTitle('作业批改').click()
  await page.getByText('上传作业', { exact: true }).click()
  const picker = page.getByTestId('homework')
  await picker.setInputFiles(process.env.KW_TEST_WORKSHEET!)
  await picker.setInputFiles(await worksheet(page))
  await page.getByText('开始批改').click()
  await expect(page.getByText('批改报告')).toBeVisible({ timeout: 540000 })
  await expect(page.getByText('共 4 题 · 失分 2 题')).toBeVisible()
  await expect(page.locator('.explanation')).toContainText('20')
  await page.getByTitle('下一页', { exact: true }).click()
  await expect(page.locator('.explanation')).toContainText('12')
  await expect(page.locator('.normalized-layer > g')).toHaveCount(1)
  await page.getByTitle('下一页', { exact: true }).click()
  await expect(page.locator('.normalized-layer > g')).toHaveCount(2)
  await expect(page.locator('.explanation')).toContainText('42')
  await page.getByTitle('上一页', { exact: true }).click()
  await expect(page.locator('.page-image img')).toHaveAttribute('alt', /两页计算.pdf 第 2 页/)
})
