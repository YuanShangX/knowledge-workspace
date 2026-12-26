import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useNavigate } from 'react-router'
import { BookMarked, FileText, Sparkles } from 'lucide-react'
import { useWorkspace } from '@/stores/workspace'
import { useChat } from '@/stores/chat'
import { get } from '@/api/client'
import type { Chat } from '@/api/chat'
import { useLibrary } from '@/api/library'
import { useNotes } from '@/api/notes'
import { inProgress, useReviewJob, useStartReview } from '@/api/reviews'
import { ReviewProgress } from '@/components/reviews/ReviewProgress'
import { useFiles } from '@/components/folder-tree/LibraryProvider'
import { FolderSelect } from '@/components/folder-tree/EntryDialog'
import { initialSources, useSourceSelection } from '@/api/sources'
import { SourcesPicker } from '@/components/folder-tree/Sources'
import { Button } from '@/components/ui/button'
import { Empty, Loading, Problem } from '@/components/ui/common'
import { dateTime } from '@/lib/utils'
export default function Reviews() {
  const { current } = useFiles()
  const { data, isPending: loadingLibrary } = useLibrary()
  const active = useWorkspace((s) => s.documentId)
  const noteId = useWorkspace((s) => s.noteId)
  const reading = data?.documents.find((d) =>
    active ? d.id === active : noteId && d.note_id === noteId,
  )
  const chat = useChat((s) => s.id)
  const chats = useQuery({ queryKey: ['chats'], queryFn: () => get<Chat[]>('/chats') })
  const history = useNotes()
  const notes = history.data?.filter((n) => n.note_type === 'review_summary')
  const sources = useSourceSelection(initialSources(reading, current))
  const [session, setSession] = useState(chat),
    [folder, destination] = useState(current)
  const [overview, mode] = useState(false)
  const hasSources = sources.selected || !!session
  const missingChat = session !== null && !chats.data?.some((c) => c.id === session)
  const navigate = useNavigate()
  const progress = useReviewJob()
  const job = progress.data
  const save = useStartReview()
  const busy = save.isPending || inProgress(job)
  const blocked =
    busy ||
    progress.isPending ||
    progress.isError ||
    loadingLibrary ||
    !hasSources ||
    missingChat ||
    sources.blocked
  const opened = useRef<string | null>(null)
  const open = (id: number) => {
    useWorkspace.getState().edit(id)
    navigate('/workspace')
  }
  useEffect(() => {
    // Only auto-open a result initiated on this still-mounted page.
    if (
      job?.status !== 'completed' ||
      !job.note_id ||
      save.data?.id !== job.id ||
      opened.current === job.id
    )
      return
    opened.current = job.id
    useWorkspace.getState().edit(job.note_id)
    navigate('/workspace')
  }, [job, save.data, navigate])

  const deleted =
    job?.note_id &&
    history.isSuccess &&
    !history.isFetching &&
    !notes?.some((note) => note.id === job.note_id)
  return (
    <div className="page scroll">
      <div className="page-inner">
        <div className="page-head">
          <div>
            <h1>复习资料</h1>
            <p>整理讲义、个人笔记和伴学对话，生成可编辑、可打印的 Markdown 笔记。</p>
          </div>
        </div>
        {progress.isPending ? (
          <Loading label="正在查询整理进度" />
        ) : progress.isError ? (
          <Problem error={progress.error} retry={progress.refetch} />
        ) : job && !deleted ? (
          <ReviewProgress key={job.id} job={job} open={open} />
        ) : null}
        <div className="split-grid">
          <form
            className="panel stack"
            onSubmit={(e) => {
              e.preventDefault()
              if (blocked) return
              const form = new FormData(e.currentTarget)
              save.mutate({
                ...sources.value,
                title: String(form.get('title') ?? ''),
                focus: String(form.get('focus') ?? ''),
                session_id: session,
                target_folder_id: folder,
                kind: overview ? 'overview' : 'review',
              })
              e.currentTarget.closest('.page')?.scrollTo({ top: 0, behavior: 'smooth' })
            }}
          >
            <fieldset className="stack review-form" disabled={busy}>
              <div className="segments">
                <button type="button" aria-pressed={!overview} onClick={() => mode(false)}>
                  复习笔记
                </button>
                <button type="button" aria-pressed={overview} onClick={() => mode(true)}>
                  资料库导读
                </button>
              </div>
              <label className="field">
                笔记标题
                <input
                  name="title"
                  required
                  maxLength={252}
                  placeholder={overview ? '课程资料导读' : '本章复习要点'}
                />
              </label>
              <div>
                <h3>选择资料</h3>
                <small>可以同时选择文件夹、文档和笔记，只整理已就绪的内容。</small>
              </div>
              <SourcesPicker {...sources} />
              <label className="field">
                附加学习对话
                <select
                  disabled={chats.isPending}
                  value={session ?? ''}
                  onChange={(e) => setSession(Number(e.target.value) || null)}
                >
                  {missingChat && (
                    <option value={session} disabled>
                      {chats.isPending ? '正在读取会话' : '原会话不可用'}
                    </option>
                  )}
                  <option value="">不附加对话</option>
                  {chats.data?.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.title}
                    </option>
                  ))}
                </select>
              </label>
              {chats.isPending ? (
                <Loading label="正在读取会话" />
              ) : chats.isError ? (
                <Problem error={chats.error} retry={chats.refetch} />
              ) : null}
              <label className="field">
                整理重点（选填）
                <textarea
                  maxLength={1000}
                  name="focus"
                  placeholder="例如，突出容易混淆的概念，每节附上自测问题"
                />
              </label>
              <label className="field">
                保存位置
                <FolderSelect value={folder} onChange={destination} />
              </label>
            </fieldset>
            {save.isError && <Problem error={save.error} />}
            {!busy && !hasSources && <small>请先选择资料、文件夹或学习对话。</small>}
            <div className="actions">
              <Button type="submit" busy={busy} disabled={blocked}>
                {!busy && <Sparkles />}
                {busy ? '正在整理' : overview ? '生成资料导读' : '生成复习笔记'}
              </Button>
            </div>
          </form>
          <aside className="panel stack">
            <h2 className="row">
              <BookMarked />
              已生成的资料
            </h2>
            {history.isPending ? (
              <Loading label="正在读取复习资料" />
            ) : history.isError ? (
              <Problem error={history.error} retry={history.refetch} />
            ) : notes?.length ? (
              notes.map((note) => (
                <button className="row item-link" key={note.id} onClick={() => open(note.id)}>
                  <FileText size={18} />
                  <span className="truncate">{note.title}</span>
                  <small>{dateTime(note.updated_at)}</small>
                </button>
              ))
            ) : (
              <Empty
                icon={FileText}
                title="还没有复习资料"
                hint="生成后可以在工作台继续编辑，或从导出菜单下载。"
              />
            )}
          </aside>
        </div>
      </div>
    </div>
  )
}
