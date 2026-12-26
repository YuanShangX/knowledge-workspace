import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Code2, Download, FileDown, PenLine, Printer, Save, X, LoaderCircle } from 'lucide-react'
import { toast } from 'sonner'
import type { CrepeBuilder } from '@milkdown/crepe/builder'
import { type Note, noteKey, saveNote, fetchNote, createNote } from '@/api/notes'
import { errorText, queries, showError } from '@/api/client'
import { useMe, type Account } from '@/api/auth'
import { backup, clearSavedDraft, draftKey, loadDraft, registerEditor } from './draft'
import { useWorkspace } from '@/stores/workspace'
import { Button } from '@/components/ui/button'
import { Loading, Problem } from '@/components/ui/common'
import { Action, Menu } from '@/components/ui/Menu'
import { Milkdown } from './Milkdown'
import { InsertNote } from './InsertNote'
import { printMarkdown, downloadMarkdown, downloadPDF } from './export'

export default function NotePanel({ id, title }: { id: number; title: string }) {
  const { data: user } = useMe()
  const mounted = useRef(false)
  const query = useQuery({ queryKey: noteKey(id), queryFn: () => fetchNote(id), staleTime: 0 })
  useEffect(() => {
    if (query.isSuccess && !query.isFetching) mounted.current = true
  }, [query.isSuccess, query.isFetching])
  if (query.isPending || !user || (!mounted.current && query.isFetching))
    return <Loading label="正在打开笔记" />
  if (query.error) return <Problem error={query.error} retry={query.refetch} />
  return <Editor key={id} note={query.data} title={title} uid={user.id} />
}
function Editor({ note, title, uid }: { note: Note; title: string; uid: number }) {
  const key = draftKey(uid, note.id)
  const [draft] = useState(() => loadDraft(key))
  const [conflict, block] = useState(
    !!draft && draft.body !== note.content_md && draft.version !== note.updated_at,
  )
  const [copying, copy] = useState(false)
  const copied = useRef(false)
  const [source, setSource] = useState(false)
  const [exporting, setExporting] = useState(false)
  const [state, status] = useState(draft && draft.body !== note.content_md ? '已恢复草稿' : '已保存')
  const [text, update] = useState(draft?.body ?? note.content_md)
  const editor = useRef<CrepeBuilder | null>(null),
    body = useRef(text),
    initialEditor = useRef(''),
    initialBody = useRef(text),
    base = useRef(conflict && draft ? { ...note, updated_at: draft.version } : note),
    timer = useRef<number | undefined>(undefined)
  const saving = useRef<Promise<void> | null>(null)
  const close = useWorkspace((s) => s.edit)
  const read = () => {
    if (!editor.current) return body.current
    const current = editor.current.getMarkdown()
    return current === initialEditor.current ? initialBody.current : current
  }
  function snapshot() {
    body.current = read()
    if (!copied.current && queries.getQueryData<Account>(['me'])?.id === uid)
      backup(key, base.current, body.current)
  }
  function change(md: string) {
    if (md === body.current) return
    body.current = md
    update(md)
    status('待保存')
    backup(key, base.current, md)
    clearTimeout(timer.current)
    timer.current = window.setTimeout(() => void flush(), 850)
  }
  async function flush() {
    clearTimeout(timer.current)
    if (conflict || queries.getQueryData<Account>(['me'])?.id !== uid) return
    if (saving.current) return saving.current
    saving.current = (async () => {
      try {
        while (base.current.content_md !== body.current) {
          status('保存中')
          base.current = await saveNote(base.current, body.current)
          clearSavedDraft(key, base.current)
        }
        status('已保存')
      } catch (error) {
        status('保存失败')
        if (errorText(error).includes('其他窗口')) block(true)
        toast.error(errorText(error), { duration: 7000 })
      } finally {
        queueMicrotask(() => {
          saving.current = null
        })
      }
    })()
    return saving.current
  }
  async function exportPDF() {
    setExporting(true)
    try {
      snapshot()
      await flush()
      if (conflict || base.current.content_md !== body.current) {
        throw Error('请先保存笔记或另存草稿，也可以直接打印本地内容')
      }
      await downloadPDF(base.current)
    } catch (e) {
      showError(e)
    } finally {
      setExporting(false)
    }
  }
  function append(value: string) {
    const original = read()
    const md = original + (original ? '\n\n' : '') + value
    editor.current?.setMarkdown(md)
    change(md)
  }
  const latest = useRef({ flush, read, append, snapshot })
  latest.current = { flush, read, append, snapshot }
  // Read the editor synchronously before its debounced Markdown listener is destroyed.
  useLayoutEffect(
    () =>
      registerEditor(async () => {
        latest.current.snapshot()
        await latest.current.flush()
        return copied.current || base.current.content_md === body.current
      }),
    [note.id],
  )
  useEffect(() => {
    if (draft && !conflict && draft.body !== base.current.content_md) void latest.current.flush()
  }, [draft, conflict])
  useEffect(() => {
    if (saving.current || conflict || base.current.updated_at === note.updated_at) return
    const local = latest.current.read()
    if (note.content_md === base.current.content_md) {
      base.current = note
      backup(key, note, local)
      return
    }
    if (local !== base.current.content_md && local !== note.content_md) {
      backup(key, base.current, local)
      block(true)
      return
    }
    base.current = note
    body.current = note.content_md
    update(note.content_md)
    editor.current?.setMarkdown(note.content_md)
    if (editor.current) {
      initialEditor.current = editor.current.getMarkdown()
      initialBody.current = note.content_md
    }
    clearSavedDraft(key, note)
    status('已保存')
  }, [note, conflict, key])
  useEffect(() => {
    const handle = (evt: Event) => {
      const ev = evt as CustomEvent<{ id: number; text: string }>
      if (ev.detail.id !== note.id) return
      ev.preventDefault()
      latest.current.append(ev.detail.text)
    }
    const leaving = (ev: BeforeUnloadEvent) => {
      latest.current.snapshot()
      if (body.current !== base.current.content_md || saving.current) {
        ev.preventDefault()
        ev.returnValue = true
      }
    }
    function ctrlS(e: KeyboardEvent) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
        e.preventDefault()
        body.current = latest.current.read()
        void latest.current.flush()
      }
    }
    window.addEventListener('zhi-insert', handle)
    window.addEventListener('beforeunload', leaving)
    window.addEventListener('keydown', ctrlS)
    return () => {
      window.removeEventListener('zhi-insert', handle)
      window.removeEventListener('beforeunload', leaving)
      window.removeEventListener('keydown', ctrlS)
    }
  }, [note.id])
  return (
    <section className="note-panel">
      <header className="pane-title">
        <strong className="truncate" title={title}>
          {title}
        </strong>
        <small className={state === '保存失败' ? 'danger' : ''}>{state}</small>
        <InsertNote id={note.id} append={append} disabled={conflict} />
        <Button
          variant="ghost"
          size="icon"
          title={source ? '所见即所得' : 'Markdown 源码'}
          onClick={() => {
            const md = read()
            change(md)
            update(md)
            setSource(!source)
          }}
        >
          {source ? <PenLine /> : <Code2 />}
        </Button>
        <Button
          variant="ghost"
          size="icon"
          title="保存笔记"
          onClick={() => {
            body.current = read()
            void flush()
          }}
        >
          <Save />
        </Button>
        <Menu
          trigger={
            <Button
              variant="ghost"
              size="icon"
              title={exporting ? '正在导出 PDF' : '导出笔记'}
              disabled={exporting}
            >
              {exporting ? <LoaderCircle className="spin" /> : <Download />}
            </Button>
          }
        >
          <Action icon={FileDown} onSelect={() => downloadMarkdown(title, read())}>
            下载 Markdown
          </Action>
          <Action icon={FileDown} onSelect={() => void exportPDF()}>
            导出 PDF
          </Action>
          <Action icon={Printer} onSelect={() => void printMarkdown(title, read()).catch(showError)}>
            打印 / 另存为 PDF
          </Action>
        </Menu>
        <Button
          title="关闭笔记"
          variant="ghost"
          size="icon"
          onClick={async () => {
            body.current = read()
            await flush()
            if (base.current.content_md === body.current) close(null)
          }}
        >
          <X />
        </Button>
      </header>
      {conflict && (
        <div role="alert" className="problem wrap">
          其他窗口已更新笔记。当前显示本地草稿，原文未被覆盖。
          <Button
            variant="outline"
            size="sm"
            busy={copying}
            onClick={async () => {
              copy(true)
              try {
                await createNote(title.slice(0, 240) + ' · 草稿', note.folder_id, read())
                copied.current = true
                sessionStorage.removeItem(key)
                toast.success('草稿已另存为笔记')
              } catch (e) {
                showError(e)
              } finally {
                copy(false)
              }
            }}
          >
            另存草稿
          </Button>
        </div>
      )}
      {source ? (
        <textarea
          className="source-view"
          aria-label="Markdown 源码"
          value={text}
          onChange={(e) => change(e.target.value)}
        />
      ) : (
        <div className="scroll flex-fill">
          <Milkdown
            initial={text}
            change={change}
            ready={(e) => {
              editor.current = e
              if (e) {
                initialEditor.current = e.getMarkdown()
                initialBody.current = body.current
              }
            }}
            fail={() => {
              toast.error('编辑器启动失败，已切换到 Markdown 源码')
              setSource(true)
            }}
          />
        </div>
      )}
    </section>
  )
}
