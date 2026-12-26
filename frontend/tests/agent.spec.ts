import { test, expect, type Page } from '@playwright/test'
import { material, signup, screenshot } from './helper'

async function ask(page: Page, text: string, turn: number) {
  const box = page.getByLabel('向伴学助手提问')
  await box.fill(text)
  await box.press('Enter')
  await expect(page.getByText('写入笔记', { exact: true })).toHaveCount(turn, { timeout: 280000 })
  return page.locator('.answer').last()
}

test('真实伴学 · 根据当前文档出题，打开试卷、判分和回顾学习画像', async ({ page }) => {
  test.skip(!process.env.KW_LIVE_AI, '需要真实模型')
  test.setTimeout(630000)
  await material(page)
  await page.getByTitle('学习工作台').click()
  await page.getByTitle('切换伴学助手').click()
  const answer = await ask(
    page,
    '请立即调用生成题目工具，用目前资料生成一份标题为「同步随堂测」的整卷测试，包含一道简单判断题，保存入库，不要告诉我答案。',
    1,
  )
  await expect(answer).toContainText('生成题目 · 完成')
  await screenshot(page, 'agent_paper')
  await answer.getByText('打开试卷', { exact: true }).click()
  await expect(page.locator('.question-card')).toHaveCount(1)
  await page.getByRole('button', { name: '提交试卷' }).click()
  await page.getByRole('button', { name: '确认提交' }).click()
  await expect(page.locator('.score-detail')).toHaveCount(1)
  await page.getByTitle('学习画像').click()
  await expect(page.locator('.insight-stats')).toContainText('1 次')
  await expect(page.locator('.insight-distribution')).toContainText('未作答')
  await page.getByRole('button', { name: '生成阶段评价' }).click()
  await expect(page.locator('.stage-report')).toContainText('判断依据', { timeout: 245000 })
  await screenshot(page, 'agent_level')
})
test('真实伴学 · 通用模式创建笔记与明日待办，工具轨迹可打开实际结果', async ({ page }) => {
  test.skip(!process.env.KW_LIVE_AI, '需要真实模型')
  test.setTimeout(600000)
  await signup(page)
  await page.getByTitle('学习工作台').click()
  await page.getByTitle('切换伴学助手').click()
  await page.getByText('通用 AI', { exact: true }).click()
  const note = await ask(
    page,
    '请直接调用工具，新建一篇标题是「队列复习」的 Markdown 笔记，正文为「队列采用先进先出策略」。只回复已完成的操作。',
    1,
  )
  await note.getByText('打开笔记', { exact: true }).click()
  await expect(page.locator('.milkdown')).toContainText('先进先出')
  const task = await ask(page, '请直接创建一条明天的待办，标题为「复习单调队列」，预计 20 分钟。', 2)
  await task.locator('.tool-result').filter({ hasText: '查看待办' }).first().click()
  await expect(page.locator('.task-item')).toContainText('复习单调队列')
  await expect(page.locator('.task-item')).toContainText('伴学助手')
})

test('真实伴学 · 当前资料结合本次会话生成复习文档并从历史打开', async ({ page }) => {
  test.skip(process.env.KW_LIVE_AI !== '1', '需要真实模型')
  test.setTimeout(470000)
  await material(page)
  await page.locator('.library-content').getByTitle('进程同步.md', { exact: true }).click()
  await page.getByTitle('切换伴学助手').click()
  await page.getByRole('button', { name: '当前文档' }).click()
  await ask(page, '请用一句话解释循环等待。', 1)
  const result = await ask(
    page,
    '请用生成复习资料工具，把当前选定文档和刚才对话整理成一篇名为「进程同步课后复习」的复习笔记，保存到资料库。突出循环等待，200 字以内。',
    2,
  )
  await expect(result).toContainText('整理复习资料 · 完成')
  await result.getByText('打开笔记', { exact: true }).click()
  const editor = page.locator('.note-panel .ProseMirror')
  await expect(editor).toContainText('进程同步.md', { timeout: 25000 })
  await expect(editor).toContainText('学习对话 #')
  await expect(editor).toContainText('循环等待')
  await screenshot(page, 'review-tool')
  await page.getByTitle('复习资料').click()
  await page.getByRole('button', { name: /进程同步课后复习/ }).click()
  await expect(editor).toContainText('本次整理范围')
})
