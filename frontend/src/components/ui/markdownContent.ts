import { createElement as h } from 'react'
import ReactMarkdown, { type Components } from 'react-markdown'
import remarkGfm from 'remark-gfm'
import remarkMath from 'remark-math'
import rehypeKatex from 'rehype-katex'

// This module is also used by the offline PDF renderer. No raw HTML, remote
// images or trusted KaTeX commands are enabled in either rendering path.
const components: Components = {
  a: ({ href, children }) => h('a', { target: '_blank', rel: 'noreferrer', href }, children),
  img: ({ alt }) => h('span', null, alt || '图片'),
}
export function markdownContent(text: string) {
  return h(
    'div',
    { className: 'markdown-body' },
    h(ReactMarkdown, {
      remarkPlugins: [remarkGfm, remarkMath],
      rehypePlugins: [rehypeKatex],
      components,
      children: text,
    }),
  )
}

export function printableNote(title: string, text: string) {
  const first = text.trimStart().split('\n', 1)[0]
  const body =
    /^#\s+/.test(first) && first.slice(1).trim() === title.trim()
      ? text.trimStart().slice(first.length).trimStart()
      : text
  return h('article', { id: 'print-note' }, h('h1', null, title), markdownContent(body))
}
