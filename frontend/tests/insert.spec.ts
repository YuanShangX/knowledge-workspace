import { test, expect } from '@playwright/test'
import { signup, screenshot } from './helper'

test('已有笔记按目录插入同名笔记，保留当前草稿和来源，空内容不写入', async ({ page }) => {
  test.setTimeout(130000)
  await signup(page)
  const post = async (path: string, data: object) => {
    const response = await page.request.post('/api/' + path, {
      headers: { 'X-Requested-With': 'KnowledgeWorkspace' },
      data,
    })
    expect(response.ok()).toBeTruthy()
    return response.json()
  }
  const folder = await post('folders', { name: '计算机专业课' })
  await post('notes', { title: '空白讲义' })
  await post('notes', { title: '课程摘要', content_md: '另一份同名笔记' })
  const original = await post('notes', {
    title: '课程摘要',
    folder_id: folder.id,
    content_md: '**操作系统** 的第四章',
  })
  const target = await post('notes', { title: '我的学习手册' })
  await page.goto('/workspace')
  await page.getByTitle('我的学习手册.md', { exact: true }).click()
  const editor = page.locator('.note-panel .ProseMirror')
  await expect(editor).toBeVisible({ timeout: 30000 })
  await editor.click()
  await page.keyboard.insertText('保留刚刚写下的导言')
  const insert = page.getByTitle('插入笔记内容')
  await insert.click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByText('我的学习手册')).toHaveCount(0)
  await dialog.getByRole('button', { name: '复习总结' }).click()
  await expect(dialog.getByText('没有符合条件的其他笔记')).toBeVisible()
  await dialog.getByRole('button', { name: '全部笔记' }).click()
  await dialog.getByRole('button', { name: /空白讲义/ }).click()
  await expect(dialog.getByRole('alert')).toHaveText('这篇笔记目前没有正文')
  await dialog.getByRole('searchbox').fill('摘要')
  await expect(dialog.locator('.item-link')).toHaveCount(2)
  await screenshot(page, 'insert-notes')
  await dialog.getByRole('button', { name: /计算机专业课/ }).click()
  await expect(editor).toContainText('保留刚刚写下的导言')
  await expect(editor.getByRole('heading')).toHaveText('课程摘要')
  await expect(editor.locator('strong')).toHaveText('操作系统')
  await expect(editor).not.toContainText('另一份同名笔记')
  await page.getByTitle('保存笔记').click()
  await expect(page.locator('.note-panel header small')).toHaveText('已保存')
  const read = async (id: number) =>
    (await (await page.request.get('/api/notes/' + id)).json()).content_md as string
  expect(await read(original.id)).toEqual(original.content_md)
  expect(await read(target.id)).toContain('保留刚刚写下的导言')
  await page.reload()
  await page.getByTitle('我的学习手册.md', { exact: true }).click()
  await expect(editor).toContainText('第四章')
  await page.getByTitle('Markdown 源码').click()
  const source = page.locator('.source-view')
  await source.fill((await source.inputValue()) + '\n\n手工补充')
  await insert.click()
  await dialog.getByRole('button', { name: /课程摘要.*根目录/ }).click()
  await expect(source).toHaveValue(/手工补充[\s\S]*另一份同名笔记/)
  await page.getByTitle('保存笔记').click()
  await expect(page.locator('.note-panel header small')).toHaveText('已保存')
  expect(await read(target.id)).toContain('另一份同名笔记')
})
