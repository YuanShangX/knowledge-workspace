import { useEffect, useRef } from 'react'
import { CrepeBuilder } from '@milkdown/crepe/builder'
import { cursor } from '@milkdown/crepe/feature/cursor'
import { listItem } from '@milkdown/crepe/feature/list-item'
import { linkTooltip } from '@milkdown/crepe/feature/link-tooltip'
import { blockEdit } from '@milkdown/crepe/feature/block-edit'
import { placeholder } from '@milkdown/crepe/feature/placeholder'
import { toolbar } from '@milkdown/crepe/feature/toolbar'
import { codeMirror, setCodeMirrorTheme } from '@milkdown/crepe/feature/code-mirror'
import { table } from '@milkdown/crepe/feature/table'
import { latex } from '@milkdown/crepe/feature/latex'
import { languages } from '@codemirror/language-data'
import { oneDark } from '@codemirror/theme-one-dark'
import { useTheme } from '@/stores/theme'
import '@milkdown/crepe/theme/common/style.css'
import '@milkdown/crepe/theme/frame.css'
import 'katex/dist/katex.min.css'
import { locale } from './locale'
import '@/styles/notes.css'

export function Milkdown({
  initial,
  change,
  ready,
  fail,
}: {
  initial: string
  change: (md: string) => void
  ready: (editor: CrepeBuilder | null) => void
  fail: (e: unknown) => void
}) {
  const root = useRef<HTMLDivElement>(null)
  const events = useRef({ change, ready, fail, initial })
  events.current = { change, ready, fail, initial }
  useEffect(() => {
    const host = document.createElement('div')
    root.current!.appendChild(host)
    let dark = useTheme.getState().theme === 'dark'
    const editor = new CrepeBuilder({
      root: host,
      defaultValue: events.current.initial,
      ariaLabel: '笔记正文',
      locale,
    })
      .addFeature(cursor)
      .addFeature(listItem)
      .addFeature(linkTooltip)
      .addFeature(blockEdit)
      .addFeature(placeholder)
      .addFeature(toolbar)
      .addFeature(codeMirror, { languages: [...languages], theme: dark ? oneDark : [] })
      .addFeature(table)
      .addFeature(latex)
    let active = true,
      created = false
    // Reconfigure the existing code blocks without replacing the document or undo history.
    function syncCodeTheme() {
      const next = useTheme.getState().theme === 'dark'
      if (!created || dark === next) return
      editor.editor.action(setCodeMirrorTheme(next ? oneDark : []))
      dark = next
    }
    const unsubscribe = useTheme.subscribe(syncCodeTheme)
    editor.on((listener) =>
      listener.markdownUpdated((_, md, prev) => {
        if (active && created && md !== prev) events.current.change(md)
      }),
    )
    editor
      .create()
      .then(() => {
        if (!active) {
          void editor.destroy()
          return
        }
        created = true
        syncCodeTheme()
        events.current.ready(editor)
      })
      .catch((error) => {
        if (active) events.current.fail(error)
      })
    return () => {
      active = false
      unsubscribe()
      if (created) {
        events.current.ready(null)
        void editor.destroy()
      }
      host.remove()
    }
  }, [])
  return <div ref={root} className="note-writing" />
}
