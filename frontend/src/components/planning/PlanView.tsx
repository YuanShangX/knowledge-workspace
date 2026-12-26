import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'
import { Archive, ArrowLeft, RefreshCcw } from 'lucide-react'
import { toast } from 'sonner'
import { api, get } from '@/api/client'
import { refreshPlanning, scopeNames, type PlanDetail } from '@/api/planning'
import { Modal, Loading, Problem } from '@/components/ui/common'
import { Button } from '@/components/ui/button'
import Markdown from '@/components/ui/Markdown'
import { TaskList } from './Tasks'
import { PlanDialog } from './PlanDialog'

function Basis({ snapshot: s }: { snapshot: PlanDetail['input_snapshot'] }) {
  return (
    <section className="panel stack plan-evidence">
      <h2>生成依据</h2>
      <div>
        <small>目标与时间</small>
        <p>
          {s.goal || '未设考试目标'} · 每日 {s.daily_minutes} 分钟
        </p>
        {s.exam_date && (
          <p>
            {s.exam_date} ·{' '}
            {s.days_to_exam! >= 0 ? '生成时还剩 ' + s.days_to_exam + ' 天' : '目标日期已过'}
          </p>
        )}
      </div>
      <div>
        <small>当时的待办完成率</small>
        <p>
          {s.history.rate === null
            ? '暂无历史任务'
            : s.history.rate + '% · 已完成 ' + s.history.done + ' / ' + s.history.total + ' 项'}
        </p>
      </div>
      <div>
        <small>近七天未掌握错题</small>
        <p>
          {s.recent_errors.length
            ? s.recent_errors
                .slice(0, 5)
                .map((e) => e.error_type || '未分类')
                .join('、')
            : '暂无'}
        </p>
      </div>
      <div>
        <small>生成时的知识状态</small>
        {s.knowledge.slice(0, 6).map((p, i) => (
          <div key={i} className="row between">
            <span>{p.name}</span>
            <b>{p.mastery_score === null ? '待测' : p.mastery_score + '%'}</b>
          </div>
        ))}
        {!s.knowledge.length && <p>暂无知识点</p>}
      </div>
      <details>
        <summary>
          参考资料 · {s.documents.length} 份
          {s.selected_count && s.selected_count > s.documents.length
            ? '（从 ' + s.selected_count + ' 份中选取）'
            : ''}
        </summary>
        {s.documents.map((d) => (
          <p key={d.id}>{d.name}</p>
        ))}
      </details>
      <details>
        <summary>每日剩余时间预算</summary>
        {Object.entries(s.available_minutes).map(([day, minutes]) => (
          <p key={day}>
            {day} · {minutes} 分钟
          </p>
        ))}
      </details>
      {s.previous && (
        <Link to={'/planning?plan=' + s.previous.id}>查看调整前计划「{s.previous.title}」</Link>
      )}
    </section>
  )
}
export function PlanView({ id, day }: { id: number; day: string }) {
  const {
    data: p,
    isPending,
    error,
    refetch,
  } = useQuery({ queryKey: ['plans', id], queryFn: () => get<PlanDetail>('/plans/' + id) })
  const [action, set] = useState(''),
    go = useNavigate()
  const archive = useMutation({
    mutationFn: () => api.post('/plans/' + id + '/archive'),
    onSuccess: async () => {
      await refreshPlanning()
      set('')
      toast.success('计划已归档')
    },
  })
  return (
    <div className="page scroll">
      <div className="page-inner">
        <div className="row between wrap">
          <Button variant="ghost" asChild>
            <Link to="/planning?tab=plans">
              <ArrowLeft />
              全部计划
            </Link>
          </Button>
          {p?.status === 'active' && (
            <div className="row wrap">
              <Button variant="outline" onClick={() => set('archive')}>
                <Archive />
                归档
              </Button>
              <Button onClick={() => set('adjust')}>
                <RefreshCcw />
                调整计划
              </Button>
            </div>
          )}
        </div>
        {isPending ? (
          <Loading />
        ) : error ? (
          <Problem error={error} retry={refetch} />
        ) : (
          <>
            <div className="page-head">
              <div>
                <h1>{p.title}</h1>
                <p>
                  {scopeNames[p.plan_scope]} · {p.start_date} 至 {p.end_date}{' '}
                  {p.status === 'archived' ? ' · 已归档' : ''}
                </p>
              </div>
              <b>完成率 {p.completion_rate}%</b>
            </div>
            <progress value={p.completion_rate} max={100} />
            <div className="split-grid">
              <div className="stack">
                <TaskList tasks={p.tasks} plans={[p]} />
                <section className="panel">
                  <Markdown text={p.content_md} />
                </section>
              </div>
              <Basis snapshot={p.input_snapshot} />
            </div>
            {action === 'archive' && (
              <Modal
                open
                title="归档学习计划"
                description="归档后，未完成的计划任务会移出日程。已完成任务和本计划的记录都会保留。"
                onClose={() => set('')}
              >
                {archive.error && <Problem error={archive.error} />}
                <div className="actions">
                  <Button busy={archive.isPending} onClick={() => archive.mutate()}>
                    确认归档
                  </Button>
                </div>
              </Modal>
            )}
            {action === 'adjust' && (
              <PlanDialog
                day={day}
                original={p}
                close={() => set('')}
                open={(id) => go('/planning?plan=' + id)}
              />
            )}
          </>
        )}
      </div>
    </div>
  )
}
