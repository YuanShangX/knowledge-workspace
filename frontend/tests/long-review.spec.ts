import { expect, test } from '@playwright/test'
import { screenshot, signup } from './helper'

test('长资料实测 · 多组整理保留开头和结尾独有的实验结论', async ({ page }) => {
  test.skip(
    process.env.KW_LIVE_AI !== '1' || process.env.KW_LONG_REVIEW !== '1',
    '需显式启用长资料的在线模型验收',
  )
  test.setTimeout(750000)
  const paragraphs = Array.from({ length: 150 }, (_, i) =>
    [
      'Experiment ' + (i + 1) + '. Compare queueing delay and throughput at a service desk.',
      'The arrival interval was ' + (i + 2) + ' seconds. Keep the order of arrivals unchanged.',
      'Record both the first response time and total waiting time. State all assumptions about the service rate.',
    ].join(' '),
  )
  const body = [
    '# 排队模型与调度实验',
    '开篇实验结论：基线方案的项目代号为海棠。',
    ...paragraphs,
    '收尾实验结论：最终方案的项目代号为银杏。',
  ].join('\n\n')
  expect(body.length).toBeGreaterThan(28000)
  await signup(page)
  await page.getByTitle('资料库', { exact: true }).click()
  await page.getByTestId('files').setInputFiles({
    name: '调度实验记录.md',
    mimeType: 'text/markdown',
    buffer: Buffer.from(body),
  })
  await page.getByText('确认上传').click()
  await expect(page.getByText('已就绪')).toBeVisible({ timeout: 240000 })
  await page.getByRole('link', { name: '复习资料', exact: true }).click()
  await page.getByLabel('笔记标题').fill('调度实验复盘')
  await page.getByLabel(/调度实验记录/).check()
  await page
    .locator('textarea[name=focus]')
    .fill(
      '务必逐字保留开篇与收尾实验结论中的中文项目代号。不要罗列重复步骤，每一组只概述实际出现的结论，控制在 150 字以内。',
    )
  await page.getByText('生成复习笔记').click()
  const status = page.getByRole('region', { name: '整理进度' })
  await expect(status).toContainText(/第 1 轮整理.*第 1 \/ [2-9]/, { timeout: 90000 })
  await screenshot(page, 'long-review-progress')
  await page.reload()
  await expect(status).toContainText(/已保存到资料库|整理失败|请检查后重新提交/, { timeout: 460000 })
  await expect(status).toContainText('已保存到资料库')
  await status.getByRole('button', { name: '打开笔记' }).click()
  const editor = page.locator('.note-panel .ProseMirror')
  await expect(editor).toContainText('海棠')
  await expect(editor).toContainText('银杏')
  await expect(editor).toContainText('调度实验记录.md')
  const sourceHeading = editor.getByRole('heading', { name: '本次整理范围', exact: true })
  await expect(sourceHeading).toHaveCount(1)
  const current = await page.request.get('/api/reviews/jobs/current')
  expect(current.ok()).toBe(true)
  const stored = await page.request.get('/api/notes/' + (await current.json()).note_id)
  expect(stored.ok()).toBe(true)
  const markdown: string = (await stored.json()).content_md
  expect(markdown.split('## 本次整理范围\n\n').at(-1)?.trim()).toBe('- 调度实验记录.md')
  // A correction such as “误以为有两份资料，实际仅有一份” is valid.
  await expect(editor).not.toContainText(
    /(?:合并|整合|根据|来自|实际共|资料共|共有|共计|来源为)\s*(?:了|这)?\s*(?:两|2)\s*份(?:资料|文件|文档)/,
  )
  await screenshot(page, 'long-review-result')
})
