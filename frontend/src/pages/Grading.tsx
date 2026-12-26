import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useMutation } from '@tanstack/react-query'
import { ArrowLeft, ChevronRight, FileUp, ScanLine } from 'lucide-react'
import { api } from '@/api/client'
import {
  jobs,
  judgments,
  ongoing,
  refreshGrading,
  useSubmission,
  useSubmissions,
  type Marked,
  type Submission,
} from '@/api/grading'
import { UploadHomework } from '@/components/grading-viewer/Upload'
import { AnnotatedPage } from '@/components/grading-viewer/AnnotatedPage'
import { Explanation, ImportErrors } from '@/components/grading-viewer/Review'
import { Button } from '@/components/ui/button'
import { Empty, Loading, Problem } from '@/components/ui/common'
import Markdown from '@/components/ui/Markdown'
import { dateTime } from '@/lib/utils'
import '@/styles/grading.css'

function Report({ job }: { job: Submission }) {
  const [page, change] = useState(0),
    [selected, set] = useState<number>()
  const pageOf = (m: Marked) =>
    job.files.slice(0, m.file_index).reduce((sum, f) => sum + f.pages, 0) + m.page_no - 1
  const pageItems = job.items.filter((i) => pageOf(i) === page)
  const active =
    pageItems.find((i) => i.id === selected) ??
    pageItems.find((i) => i.judgment !== 'correct') ??
    pageItems[0]
  function select(item: Marked) {
    set(item.id)
    change(pageOf(item))
    document.querySelector('.grading-sidebar .explanation')?.scrollIntoView({ block: 'nearest' })
  }
  const retry = useMutation({
    mutationFn: () => api.post('/grading/' + job.id + '/retry'),
    onSuccess: () => refreshGrading(),
  })
  return (
    <div className="grading-layout">
      <AnnotatedPage job={job} page={page} active={active} change={change} select={select} />
      <aside className="grading-sidebar panel scroll stack">
        {ongoing(job) ? (
          <>
            <Loading label={job.status === 'pending' ? '等待批改' : '正在独立识别与判分'} />
            <progress value={job.processed_pages} max={job.page_count} />
            <p className="muted">
              已处理 {job.processed_pages} / {job.page_count} 页。离开页面后将继续批改。
            </p>
          </>
        ) : job.status === 'failed' ? (
          <>
            <Problem error={new Error(job.overall_comment || '批改中断')} />
            <Button busy={retry.isPending} onClick={() => retry.mutate()}>
              继续批改
            </Button>
            {retry.error && <Problem error={retry.error} />}
          </>
        ) : (
          <>
            <div className="report-overview stack">
              <div className="row between">
                <h2>批改报告</h2>
                <small>
                  共 {job.total_questions} 题 · 失分 {job.wrong_count} 题
                </small>
              </div>
              <details open>
                <summary>AI 初评</summary>
                <Markdown text={job.overall_comment || ''} />
              </details>
            </div>
            <div>
              <div className="row between">
                <h3>逐题查看</h3>
                <small>{job.items.filter((i) => i.needs_review).length} 题待复核</small>
              </div>
              <div className="grading-toc">
                {job.items.map((i) => (
                  <button
                    key={i.id}
                    onClick={() => select(i)}
                    aria-pressed={i.id === active?.id}
                    title={
                      '第 ' +
                      (pageOf(i) + 1) +
                      ' 页 · 第 ' +
                      i.question_no +
                      ' 题 · ' +
                      judgments[i.judgment]
                    }
                    className={i.judgment}
                  >
                    {i.question_no}
                    {i.needs_review ? ' ?' : ''}
                  </button>
                ))}
              </div>
            </div>
            {active ? (
              <Explanation item={active} job={job} key={active.id} />
            ) : (
              <p className="muted">该页未识别出题目，可切换页面或点击其他题号。</p>
            )}
          </>
        )}
      </aside>
    </div>
  )
}
function Detail({ id }: { id: number }) {
  const { data: job, isPending, error, refetch } = useSubmission(id)
  return (
    <div className="page scroll">
      <div className="grading-detail">
        <div className="row between wrap">
          <div className="row wrap">
            <Button asChild variant="ghost" size="sm">
              <Link to="/grading">
                <ArrowLeft />
                全部作业
              </Link>
            </Button>
            <h2>{job?.title}</h2>
            <small>
              #{id} · {job?.subject}
            </small>
          </div>
          {job?.status === 'completed' && <ImportErrors job={job} />}
        </div>
        {isPending ? (
          <Loading />
        ) : error ? (
          <Problem error={error} retry={refetch} />
        ) : (
          <Report job={job} />
        )}
      </div>
    </div>
  )
}
function Listing() {
  const { data, error, isPending, refetch } = useSubmissions()
  const [adding, show] = useState(false),
    [, set] = useSearchParams()
  return (
    <div className="page scroll">
      <div className="page-inner">
        <div className="page-head">
          <div>
            <h1>作业批改</h1>
            <p>上传照片或 PDF，在原图上查看批注和逐题解析。</p>
          </div>
          <Button onClick={() => show(true)}>
            <FileUp />
            上传作业
          </Button>
        </div>
        {isPending ? (
          <Loading />
        ) : error ? (
          <Problem error={error} retry={refetch} />
        ) : !data.length ? (
          <div className="panel">
            <Empty
              icon={ScanLine}
              title="还没有批改记录"
              hint="尽量正对纸面拍摄，保留完整题干和作答。批改过程与日常对话隔离。"
            />
          </div>
        ) : (
          <div className="panel assignment-list">
            {data.map((j) => (
              <Link className="item-link row" to={'/grading?id=' + j.id} key={j.id}>
                <ScanLine size={20} />
                <div className="flex-fill">
                  <strong>{j.title}</strong>
                  <div>
                    <small>
                      #{j.id} · {j.subject && j.subject + ' · '}
                      {j.page_count} 页 · {dateTime(j.created_at)}
                    </small>
                  </div>
                </div>
                <small>
                  {ongoing(j)
                    ? j.processed_pages + ' / ' + j.page_count + ' 页'
                    : j.status === 'completed'
                      ? j.total_questions + ' 题，失分 ' + j.wrong_count + ' 题'
                      : ''}
                </small>
                <span className={j.status === 'failed' ? 'tag-warn' : 'tag-ok'}>{jobs[j.status]}</span>
                <ChevronRight size={16} />
              </Link>
            ))}
          </div>
        )}
        {adding && <UploadHomework close={() => show(false)} open={(id) => set({ id: String(id) })} />}
      </div>
    </div>
  )
}
export default function Grading() {
  const [params] = useSearchParams()
  const id = Number(params.get('id'))
  return id ? <Detail key={id} id={id} /> : <Listing />
}
