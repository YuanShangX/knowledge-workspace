import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { toast } from 'sonner'
import { ChartNoAxesColumn, Play, Square, Timer } from 'lucide-react'
import { clockText, duration, refreshPlanning, useRecord, type Task } from '@/api/planning'
import { useFocus } from '@/stores/focus'
import { api } from '@/api/client'
import { Button } from '@/components/ui/button'
import { Modal, Problem, Loading } from '@/components/ui/common'
import { dateTime } from '@/lib/utils'

export function FocusPanel({
  tasks,
  chosen,
  choose,
}: {
  tasks: Task[]
  chosen: number | null
  choose: (id: number | null) => void
}) {
  const [minutes, set] = useState(25),
    [confirm, show] = useState(false)
  const { timer, remaining } = useFocus()
  const active = tasks.find((t) => t.id === timer?.task_id),
    ready = tasks.filter((t) => t.status !== 'done')
  const target = ready.some((t) => t.id === chosen) ? chosen : null
  const control = useMutation({
    mutationFn: () =>
      timer
        ? api.post('/focus/' + timer.id + '/stop')
        : api.post('/focus', { task_id: target, planned_minutes: minutes }),
    onSuccess: async (res) => {
      await refreshPlanning()
      show(false)
      toast.success(res.data.status === 'running' ? '已开始专注' : '专注记录已保存')
    },
    onError: () => {
      show(false)
      void refreshPlanning()
    },
  })
  const seconds = timer ? remaining : minutes * 60,
    ratio = timer ? 1 - remaining / (timer.planned_minutes * 60) : 0
  return (
    <section id="focus" className="panel stack focus-panel">
      <h2 className="row">
        <Timer size={19} />
        番茄钟
      </h2>
      <div
        className="focus-face"
        style={{ background: `conic-gradient(var(--brand) ${100 * ratio}%, var(--track) 0)` }}
      >
        <div>
          <strong>{clockText(seconds)}</strong>
          <small>{timer ? '正在专注' : '准备专注'}</small>
        </div>
      </div>
      {timer ? (
        <>
          <p>{active?.title ?? (timer.task_id ? '关联任务 #' + timer.task_id : '自由专注')}</p>
          <Button variant="outline" onClick={() => show(true)}>
            <Square />
            结束专注
          </Button>
        </>
      ) : (
        <>
          <div className="segments">
            {[25, 50].map((m) => (
              <button key={m} aria-pressed={minutes === m} onClick={() => set(m)}>
                {m} 分钟
              </button>
            ))}
          </div>
          <label className="field">
            关联任务
            <select value={target ?? ''} onChange={(e) => choose(Number(e.target.value) || null)}>
              <option value="">自由专注</option>
              {ready.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.title}
                </option>
              ))}
            </select>
          </label>
          <Button onClick={() => control.mutate()} busy={control.isPending}>
            <Play />
            开始专注
          </Button>
        </>
      )}
      {control.error && <Problem error={control.error} />}
      {timer && confirm && (
        <Modal
          open
          title="提前结束专注"
          description="将记录已专注的时长，本次不计入完成的番茄数。待办需要单独勾选完成。"
          onClose={() => show(false)}
        >
          <div className="actions">
            <Button variant="outline" onClick={() => show(false)}>
              继续专注
            </Button>
            <Button busy={control.isPending} onClick={() => control.mutate()}>
              确认结束
            </Button>
          </div>
        </Modal>
      )}
    </section>
  )
}
export function StudyStats({ tasks }: { tasks: Task[] }) {
  const [week, set] = useState(false),
    { data, isPending, error, refetch } = useRecord()
  if (isPending) return <Loading />
  if (error) return <Problem error={error} retry={refetch} />
  const row = week ? data.week : data.day
  return (
    <section className="panel stack study-stats">
      <div className="row between wrap">
        <h2 className="row">
          <ChartNoAxesColumn size={18} />
          学习统计
        </h2>
        <div className="segments">
          <button aria-pressed={!week} onClick={() => set(false)}>
            今日
          </button>
          <button aria-pressed={week} onClick={() => set(true)}>
            本周
          </button>
        </div>
      </div>
      <div className="stat-trio">
        <div>
          <small>专注时长</small>
          <b>{duration(row.seconds)}</b>
        </div>
        <div>
          <small>完成番茄</small>
          <b>{row.completed} 个</b>
        </div>
        <div>
          <small>任务完成率</small>
          <b>{row.tasks.rate === null ? '暂无' : row.tasks.rate + '%'}</b>
        </div>
      </div>
      <details>
        <summary>本周专注记录 · {data.sessions.length} 次</summary>
        <div className="session-history">
          {data.sessions.map((s) => (
            <div className="row between" key={s.id}>
              <div className="flex-fill">
                <p>
                  {tasks.find((t) => t.id === s.task_id)?.title ??
                    (s.task_id ? '待办 #' + s.task_id : '自由专注')}
                </p>
                <small>{dateTime(s.started_at)}</small>
              </div>
              <small>
                {s.status === 'running'
                  ? '进行中'
                  : (s.status === 'aborted' ? '提前结束' : '已完成') +
                    ' · ' +
                    duration(s.actual_seconds)}
              </small>
            </div>
          ))}
        </div>
      </details>
    </section>
  )
}
