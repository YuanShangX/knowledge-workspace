import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'
import { BookCheck, Check, NotebookPen, RotateCcw } from 'lucide-react'
import { toast } from 'sonner'
import { api, get, showError } from '@/api/client'
import { useKnowledge } from '@/api/knowledge'
import { openNote, type Note } from '@/api/notes'
import { labelOf, refreshPractice, type Wrong } from '@/api/practice'
import { FolderSelect } from '@/components/folder-tree/EntryDialog'
import { PointSelect } from '@/components/knowledge/PointForm'
import { Button } from '@/components/ui/button'
import { Loading, Problem, Empty, Modal } from '@/components/ui/common'
import Markdown from '@/components/ui/Markdown'
import { dateTime, today } from '@/lib/utils'

interface Filters {
  start?: string
  end?: string
  knowledge_point_id?: number
  error_type?: string
  mastered?: boolean
}
function SummaryDialog({
  filters,
  count,
  close,
}: {
  filters: Filters
  count: number
  close: () => void
}) {
  const [folder, place] = useState<number | null>(null)
  const go = useNavigate()
  const summarize = useMutation({
    mutationFn: async (title: string) =>
      (
        await api.post<Note>(
          '/practice/wrong/summarize',
          { ...filters, target_folder_id: folder, title },
          { timeout: 420000 },
        )
      ).data,
    onSuccess: (note) => {
      openNote(note)
      go('/workspace')
      toast.success('错题笔记已保存')
    },
  })
  return (
    <Modal
      open
      title="归纳错题"
      description={'将当前筛选的 ' + count + ' 道错题按知识点与错因整理成复习笔记。'}
      onClose={() => {
        if (!summarize.isPending) close()
      }}
    >
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault()
          summarize.mutate(String(new FormData(e.currentTarget).get('title')))
        }}
      >
        <label className="field">
          笔记标题
          <input name="title" required defaultValue={'错题归纳 ' + today()} maxLength={252} />
        </label>
        <label className="field">
          保存位置
          <FolderSelect value={folder} onChange={place} />
        </label>
        {summarize.isError && <Problem error={summarize.error} />}
        <Button busy={summarize.isPending} type="submit">
          {summarize.isPending ? '正在分析错因…' : '生成错题笔记'}
        </Button>
      </form>
    </Modal>
  )
}
function ErrorEntry({ entry: w, name }: { entry: Wrong; name?: string }) {
  const s = w.snapshot
  const update = useMutation({
    mutationFn: (payload: object) => api.patch('/practice/wrong/' + w.id, payload),
    onSuccess: () => {
      void refreshPractice()
      toast.success('错题已更新')
    },
    onError: showError,
  })
  return (
    <details className="panel wrong-entry">
      <summary>
        <div className="stack">
          <div className="row wrap">
            <b className={w.is_mastered ? 'tag-ok' : 'tag-warn'}>
              {w.is_mastered ? '已掌握' : '待巩固'}
            </b>
            <small>
              {name ?? '未关联知识点'} · {w.error_type || '未分类'} · 错 {w.wrong_count} 次 · 复习{' '}
              {w.review_count} 次
            </small>
            <small>{dateTime(w.last_wrong_at)}</small>
          </div>
          <strong>{s.stem_md}</strong>
        </div>
      </summary>
      <div className="stack wrong-content">
        {s.options?.map((v, i) => (
          <Markdown key={i} text={labelOf(i) + '　' + v} />
        ))}
        <div className="form-grid">
          <div>
            <small>我的答案</small>
            <Markdown text={w.answer || '未作答'} />
          </div>
          <div>
            <small>参考答案</small>
            <Markdown text={s.correct_answer || '见下方解析'} />
          </div>
        </div>
        {s.feedback && <Markdown text={s.feedback} />}
        {s.explanation_md && <Markdown text={s.explanation_md} />}
        <form
          className="row wrap"
          onSubmit={(e) => {
            e.preventDefault()
            update.mutate({ error_type: new FormData(e.currentTarget).get('reason') })
          }}
        >
          <label className="row">
            错因
            <input name="reason" maxLength={64} required defaultValue={w.error_type} />
          </label>
          <Button size="sm" variant="ghost" type="submit" disabled={update.isPending}>
            修改错因
          </Button>
        </form>
        <div className="row wrap">
          {w.question_id && (
            <Button asChild variant="outline">
              <Link to={'/practice?question=' + w.question_id}>
                <RotateCcw />
                重新练习
              </Link>
            </Button>
          )}
          {s.submission_id && (
            <Button asChild variant="outline">
              <Link to={'/grading?id=' + s.submission_id}>查看原作业</Link>
            </Button>
          )}
          <Button
            variant="outline"
            disabled={update.isPending}
            onClick={() => update.mutate({ reviewed: true })}
          >
            记录复习
          </Button>
          <Button
            disabled={update.isPending}
            variant="soft"
            onClick={() => update.mutate({ is_mastered: !w.is_mastered })}
          >
            <Check />
            {w.is_mastered ? '标为待巩固' : '标为已掌握'}
          </Button>
        </div>
      </div>
    </details>
  )
}
export function WrongBook() {
  const [filters, set] = useState<Filters>({}),
    [dialog, show] = useState(false)
  const { data: points = [] } = useKnowledge()
  const results = useQuery({
    queryKey: ['practice', 'wrong', filters],
    queryFn: () => get<Wrong[]>('/practice/wrong', filters),
  })
  const all = useQuery({
    queryKey: ['practice', 'wrong', {}],
    queryFn: () => get<Wrong[]>('/practice/wrong'),
  })
  const categories = new Set(all.data?.map((w) => w.error_type).filter(Boolean))
  if (filters.error_type) categories.add(filters.error_type)
  return (
    <>
      <div className="panel stack">
        <div className="wrong-filters">
          <PointSelect
            value={filters.knowledge_point_id ?? null}
            set={(id) => set({ ...filters, knowledge_point_id: id ?? undefined })}
            empty="全部知识点"
          />
          <label className="field">
            错因分类
            <select
              value={filters.error_type ?? ''}
              onChange={(e) => set({ ...filters, error_type: e.target.value || undefined })}
            >
              <option value="">全部错因</option>
              {[...categories].map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          <label className="field">
            状态
            <select
              value={String(filters.mastered ?? '')}
              onChange={(e) =>
                set({ ...filters, mastered: e.target.value ? e.target.value === 'true' : undefined })
              }
            >
              <option value="">全部状态</option>
              <option value="false">待巩固</option>
              <option value="true">已掌握</option>
            </select>
          </label>
          <label className="field">
            开始日期
            <input
              type="date"
              value={filters.start ?? ''}
              max={filters.end}
              onChange={(e) => set({ ...filters, start: e.target.value || undefined })}
            />
          </label>
          <label className="field">
            结束日期
            <input
              type="date"
              value={filters.end ?? ''}
              min={filters.start}
              onChange={(e) => set({ ...filters, end: e.target.value || undefined })}
            />
          </label>
        </div>
        <div className="row wrap between">
          <small>按最近出错时间筛选 · {results.data?.length ?? 0} 道</small>
          <div className="row">
            <Button variant="ghost" onClick={() => set({})}>
              清除筛选
            </Button>
            <Button disabled={!results.data?.length} onClick={() => show(true)}>
              <NotebookPen />
              归纳为笔记
            </Button>
          </div>
        </div>
      </div>
      {results.isPending ? (
        <Loading />
      ) : results.error ? (
        <Problem error={results.error} retry={results.refetch} />
      ) : results.data.length ? (
        results.data.map((w) => (
          <ErrorEntry
            key={w.id}
            entry={w}
            name={points.find((p) => p.id === w.knowledge_point_id)?.name}
          />
        ))
      ) : (
        <Empty
          icon={BookCheck}
          title="当前范围没有错题"
          hint="练习中的错题，以及作业批改后确认导入的错题，会出现在这里。"
        />
      )}
      {dialog && (
        <SummaryDialog filters={filters} count={results.data?.length ?? 0} close={() => show(false)} />
      )}
    </>
  )
}
