// This process receives a note through stdin, renders trusted components and
// writes only the PDF to stdout. It never connects to the running application.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { chromium } from 'playwright-core'
import { printableNote } from '../src/components/ui/markdownContent.ts'

const read = (path) => readFileSync(new URL(path, import.meta.url), 'utf8')
function printStyles() {
  const dist = '../node_modules/katex/dist/'
  const fonts = read(dist + 'katex.min.css').replace(
    /src:url\((fonts\/[\w-]+\.woff2)\)[^}]+/g,
    (_, file) => {
      const encoded = readFileSync(new URL(dist + file, import.meta.url)).toString('base64')
      return 'src:url(data:font/woff2;base64,' + encoded + ') format("woff2")'
    },
  )
  return [fonts, read('../src/styles/markdown.css'), read('../src/styles/print.css')].join('\n')
}

async function render({ title, content_md }) {
  const body = renderToStaticMarkup(printableNote(title, content_md))
  const channel =
    process.env.PDF_BROWSER_CHANNEL || (process.platform === 'win32' ? 'msedge' : undefined)
  const browser = await chromium.launch({
    channel,
    headless: true,
    chromiumSandbox: true,
    timeout: 15000,
  })
  try {
    const page = await browser.newPage({
      javaScriptEnabled: false,
      offline: true,
      serviceWorkers: 'block',
      locale: 'zh-CN',
    })
    await page.route('**/*', (route) => route.abort())
    await page.emulateMedia({ media: 'print' })
    const policy = "default-src 'none'; base-uri 'none'; style-src 'unsafe-inline'; font-src data:"
    await page.setContent(
      '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">' +
        '<meta http-equiv="Content-Security-Policy" content="' +
        policy +
        '"><style>' +
        printStyles() +
        '</style></head>' +
        '<body>' +
        body +
        '</body></html>',
    )
    await page.evaluate(async () => {
      await document.fonts.ready
      // Fit otherwise indivisible equations to the A4 text area (210 - 2 × 19 mm).
      const article = document.querySelector('article')
      article.style.width = '172mm'
      for (const el of article.querySelectorAll('.katex-display')) {
        if (el.scrollWidth > el.clientWidth && el.clientWidth > 0)
          el.style.fontSize = (el.clientWidth / el.scrollWidth) * 98 + '%'
      }
      article.style.width = ''
    })
    return await page.pdf({
      format: 'A4',
      printBackground: true,
      preferCSSPageSize: true,
      tagged: true,
      outline: true,
    })
  } finally {
    await browser.close()
  }
}

try {
  const chunks = []
  for await (const piece of process.stdin) chunks.push(piece)
  const data = JSON.parse(Buffer.concat(chunks).toString('utf8'))
  const bytes = await render(data)
  process.stdout.write(bytes)
} catch (error) {
  // Avoid sending note text or resource paths to application logs.
  process.stderr.write('PDF conversion failed (' + error.name + ')\n')
  process.exitCode = 1
}
