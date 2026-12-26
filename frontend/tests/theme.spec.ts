import { expect, test, type Locator, type Page } from '@playwright/test'
import { screenshot, signup } from './helper'

async function choose(page: Page, name: string) {
  await page.getByTitle('切换主题').click()
  await page.getByRole('menuitemradio', { name, exact: true }).click()
  await expect(page.getByRole('menu')).toBeHidden()
  await expect(page.getByTitle('切换主题')).toHaveAccessibleName('切换主题，当前为' + name)
}

async function checkTheme(page: Page, theme: 'light' | 'dark' | 'lake') {
  const root = page.locator('html')
  await expect(root).toHaveAttribute('data-theme', theme)
  await expect(root).toHaveCSS('color-scheme', theme === 'dark' ? 'dark' : 'light')
  const canvas = await root.evaluate((el) => getComputedStyle(el).getPropertyValue('--canvas').trim())
  await expect(page.locator('meta[name=theme-color]')).toHaveAttribute('content', canvas)
}

// Measure rendered text against its nearest opaque background, including inherited colors.
async function readable(target: Locator) {
  await expect(target).toBeVisible()
  const ratio = () =>
    target.evaluate((el) => {
      const luminance = (color: string) => {
        const [r, g, b] = color
          .match(/[\d.]+/g)!
          .map(Number)
          .map((n) => {
            const c = n / 255
            return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
          })
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
      }
      let bg = el
      while (getComputedStyle(bg).backgroundColor === 'rgba(0, 0, 0, 0)' && bg.parentElement)
        bg = bg.parentElement
      const a = luminance(getComputedStyle(el).color)
      const b = luminance(getComputedStyle(bg).backgroundColor)
      return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05)
    })
  await expect.poll(ratio).toBeGreaterThanOrEqual(4.5)
}

test('登录与注册共用主题，首屏恢复，跟随系统实时响应并跨标签同步', async ({ page, context }) => {
  await page.emulateMedia({ colorScheme: 'dark' })
  await page.addInitScript(() => {
    document.addEventListener('readystatechange', () => {
      if (document.readyState === 'interactive')
        document.documentElement.dataset.beforeApp = document.documentElement.dataset.theme
    })
  })
  await page.goto('/login')
  await expect(page.getByRole('heading', { name: '欢迎回来' })).toBeVisible()
  await checkTheme(page, 'light')
  await readable(page.getByRole('button', { name: '登录' }))
  await screenshot(page, 'theme-login-light')
  await choose(page, '深色')
  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('data-before-app', 'dark')
  await expect(page.getByTitle('切换主题')).toBeVisible()
  await checkTheme(page, 'dark')
  await readable(page.getByRole('button', { name: '登录' }))
  await screenshot(page, 'theme-login-dark')
  await page.getByText('创建账号').click()
  await page.locator('[name=username]').fill('保留输入')
  await page.getByTitle('切换主题').press('Enter')
  await expect(page.getByRole('menuitemradio', { name: '深色' })).toBeChecked()
  await expect(page.getByRole('menuitemradio', { name: '浅色' })).toBeFocused()
  await page.keyboard.press('End')
  await expect(page.getByRole('menuitemradio', { name: '跟随系统' })).toBeFocused()
  await page.keyboard.press('Enter')
  await expect(page.getByTitle('切换主题')).toContainText('跟随系统')
  await expect(page.locator('[name=username]')).toHaveValue('保留输入')
  await page.emulateMedia({ colorScheme: 'light' })
  await checkTheme(page, 'light')
  await page.emulateMedia({ colorScheme: 'dark' })
  await checkTheme(page, 'dark')
  await page.reload()
  await expect(page.locator('html')).toHaveAttribute('data-before-app', 'dark')
  await page.locator('[name=username]').fill('跨标签保留输入')
  const other = await context.newPage()
  await other.emulateMedia({ colorScheme: 'light' })
  await other.goto('/login')
  await expect(other.getByTitle('切换主题')).toContainText('跟随系统')
  await checkTheme(other, 'light')
  await choose(other, '湖绿')
  await checkTheme(page, 'lake')
  await page.emulateMedia({ colorScheme: 'light' })
  await checkTheme(page, 'lake')
  await screenshot(page, 'theme-register-lake')
  await expect(page.locator('[name=username]')).toHaveValue('跨标签保留输入')
  await other.evaluate(() => localStorage.removeItem('zhi-theme'))
  await checkTheme(page, 'light')
  await other.close()
})

test('失效偏好回到浅色，浏览器拒绝存储仍能切换', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('zhi-theme', 'unknown')
    const original = Storage.prototype.setItem
    Storage.prototype.setItem = function (key, value) {
      if (key === 'zhi-theme') throw new DOMException('Storage unavailable', 'QuotaExceededError')
      original.call(this, key, value)
    }
  })
  await page.goto('/login')
  await expect(page.getByTitle('切换主题')).toContainText('浅色')
  await choose(page, '深色')
  await checkTheme(page, 'dark')
  await expect(page.getByText(/本次切换仅在当前页面生效/)).toBeVisible()
  await page.reload()
  await expect(page.getByTitle('切换主题')).toContainText('浅色')
})

test('个人设置、折叠侧栏与手机全部菜单即时同步，表单内容保留', async ({ page }) => {
  await signup(page)
  await checkTheme(page, 'light')
  await expect(page.getByRole('radio', { name: '浅色' })).toBeChecked()
  await screenshot(page, 'theme-settings-light')
  const subject = page.getByLabel('学习科目')
  await subject.fill('数据结构')
  await page.getByRole('radio', { name: '浅色' }).press('ArrowRight')
  await checkTheme(page, 'dark')
  await expect(subject).toHaveValue('数据结构')
  await readable(page.locator('.nav-rail nav a.active'))
  await readable(subject)
  await readable(page.getByText('切换后自动保存在此浏览器'))
  await screenshot(page, 'theme-settings-dark')
  await page.getByText('修改密码').click()
  const dialog = page.getByRole('dialog')
  await readable(dialog.getByRole('heading'))
  await readable(dialog.getByLabel('当前密码'))
  await page.keyboard.press('Escape')
  await page.getByTitle('折叠导航').click()
  await choose(page, '湖绿')
  await checkTheme(page, 'lake')
  await expect(page.getByRole('radio', { name: '湖绿' })).toBeChecked()
  await page.setViewportSize({ width: 350, height: 680 })
  await page.getByRole('button', { name: '全部功能' }).click()
  await dialog.getByText('深色', { exact: true }).click()
  await checkTheme(page, 'dark')
  await expect(dialog.getByRole('radio', { name: '深色' })).toBeChecked()
  expect(await dialog.evaluate((el) => el.scrollWidth <= el.clientWidth)).toBeTruthy()
  await screenshot(page, 'theme-mobile-picker')
  await dialog.getByRole('link', { name: '个人设置' }).click()
  await expect(dialog).toBeHidden()
  await expect(page.getByRole('radio', { name: '深色' })).toBeChecked()
  expect(await page.locator('.page').evaluate((el) => el.scrollWidth <= el.clientWidth)).toBeTruthy()
  await screenshot(page, 'theme-mobile-settings')
  await page.reload()
  await expect(page.getByRole('radio', { name: '深色' })).toBeChecked()
})

test('工作台在不同主题间保留笔记与聊天草稿，编辑器与分栏同步', async ({ page }) => {
  await signup(page)
  const saved = await page.request.post('/api/notes', {
    headers: { 'X-Requested-With': 'KnowledgeWorkspace' },
    data: {
      title: '学习笔记',
      content_md:
        '## 二叉树\n\n> 每个节点至多有两个子节点。\n\n~~~python\ndef preorder(root):\n    if root:\n        print(root.val)\n        preorder(root.left)\n        preorder(root.right)\n~~~\n\n记录遍历顺序。',
    },
  })
  expect(saved.ok()).toBeTruthy()
  await page.goto('/workspace')
  await page.getByTitle('学习笔记.md', { exact: true }).click()
  const editor = page.locator('.note-panel .ProseMirror')
  await expect(editor).toContainText('二叉树', { timeout: 35000 })
  const code = editor.locator('.cm-editor')
  await expect(code.locator('.cm-line span').first()).toBeVisible()
  const initialCodeColor = await code.evaluate((el) => getComputedStyle(el).backgroundColor)
  await editor.getByText('记录遍历顺序。').click()
  await page.keyboard.press('Control+End')
  await page.keyboard.insertText('保留这次补充。')
  await page.getByTitle('切换伴学助手').click()
  const chat = page.getByLabel('向伴学助手提问')
  await chat.fill('怎样判断遍历顺序？')
  await screenshot(page, 'theme-workspace-light')
  await choose(page, '深色')
  await checkTheme(page, 'dark')
  await expect(editor).toContainText('保留这次补充。')
  await expect(chat).toHaveValue('怎样判断遍历顺序？')
  await readable(editor.locator('blockquote').first())
  await expect(code).not.toHaveCSS('background-color', initialCodeColor)
  await readable(code.locator('.cm-content'))
  await readable(chat)
  await readable(page.locator('.tree-row.selected .tree-main').first())
  await screenshot(page, 'theme-workspace-dark')
  await editor.getByText(/保留这次补充/).click()
  await page.keyboard.press('Control+z')
  await expect(editor).not.toContainText('保留这次补充。')
  await page.keyboard.press('Control+Shift+z')
  await expect(editor).toContainText('保留这次补充。')
  await page.getByTitle('Markdown 源码', { exact: true }).click()
  const source = page.locator('.source-view')
  await expect(source).toHaveValue(/保留这次补充/)
  await readable(source)
  await choose(page, '浅色')
  await expect(source).toHaveValue(/保留这次补充/)
  await expect(chat).toHaveValue('怎样判断遍历顺序？')
  await page.getByTitle('所见即所得').click()
  await expect(code).toHaveCSS('background-color', initialCodeColor)
})

test('深色主题覆盖各模块的页面与控件，切页时保持选择', async ({ page }) => {
  await signup(page)
  await choose(page, '深色')
  for (const name of [
    '资料库',
    '复习资料',
    '知识图谱',
    '练习中心',
    '作业批改',
    '计划与专注',
    '考试信息',
    '学习画像',
  ]) {
    await page.getByTitle(name, { exact: true }).click()
    const heading = page.locator('main h1')
    await expect(heading).toHaveText(name === '资料库' ? '我的资料' : name)
    await checkTheme(page, 'dark')
    await readable(heading)
    await readable(page.locator('main .page-head p').first())
    await expect(page.locator('main .problem')).toHaveCount(0)
    if (name === '计划与专注') {
      await readable(page.locator('.week-picker button[aria-pressed=true] b'))
      await readable(page.locator('.focus-face strong'))
    }
    if (name === '考试信息') await readable(page.locator('.exam-list button[aria-pressed=true]'))
    await screenshot(page, 'theme-' + name)
  }
})
