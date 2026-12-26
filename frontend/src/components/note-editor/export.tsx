import { createRoot } from 'react-dom/client'
import { flushSync } from 'react-dom'
import { isAxiosError } from 'axios'
import { api } from '@/api/client'
import type { Note } from '@/api/notes'
import { printableNote } from '@/components/ui/markdownContent'
import '@/styles/markdown.css'
import '@/styles/print.css'

function download(filename: string, blob: Blob) {
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = filename
  a.click()
  setTimeout(() => URL.revokeObjectURL(a.href), 30000)
}
export function downloadMarkdown(title: string, md: string) {
  download(title + '.md', new Blob([md], { type: 'text/markdown;charset=utf-8' }))
}
export async function downloadPDF(note: Note) {
  try {
    const response = await api.post<Blob>(
      '/notes/' + note.id + '/pdf',
      { expected_updated_at: note.updated_at },
      { responseType: 'blob', timeout: 75000 },
    )
    download(note.title + '.pdf', response.data)
  } catch (e) {
    if (isAxiosError(e) && e.response?.data instanceof Blob) {
      const message = await e.response.data
        .text()
        .then((text) => JSON.parse(text).detail)
        .catch(() => null)
      if (typeof message === 'string') throw Error(message)
    }
    throw e
  }
}
export async function printMarkdown(title: string, md: string) {
  const target = document.createElement('div')
  document.body.appendChild(target)
  const root = createRoot(target)
  const previous = document.title
  document.title = title
  try {
    flushSync(() => root.render(printableNote(title, md)))
    await document.fonts.ready
    window.print()
  } finally {
    document.title = previous
    root.unmount()
    target.remove()
  }
}
