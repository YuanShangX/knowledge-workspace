import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { CalendarDays, ChevronLeft, ChevronRight, Sparkles } from 'lucide-react'
import {
  dateShift,
  scopeNames,
  useClock,
  usePlans,
  useTasks,
  weekStart,
  type Plan,
  type Task,
} from '@/api/planning'
import { TaskList } from '@/components/planning/Tasks'
import { PlanDialog } from '@/components/planning/PlanDialog'
import { PlanView } from '@/components/planning/PlanView'
import { StudyStats, FocusPanel } from '@/components/planning/Focus'
import { Empty, Loading, Problem } from '@/components/ui/common'
import { Button } from '@/components/ui/button'
import '@/styles/planning.css'

function Calendar({
  day,
  today,
  set,
  tasks,
}: {
  day: string
  today: string
  set: (day: string) => void
  tasks: Task[]
}) {
  const monday = weekStart(day)
  return (
    <section className="panel stack calendar">
      <div className="row between wrap">
        <label className="row">
          <CalendarDays size={18} />
          <input
            aria-label="查看日期"
            type="date"
            value={day}
            onChange={(e) => {
              if (e.target.value) set(e.target.value)
            }}
          />
        </label>
        <div className="row">
          <Button variant="outline" size="sm" onClick={() => set(today)}>
            今天
          </Button>
          <Button variant="ghost" size="icon" title="上一周" onClick={() => set(dateShift(day, -7))}>
            <ChevronLeft />
          </Button>
          <Button variant="ghost" size="icon" title="下一周" onClick={() => set(dateShift(day, 7))}>
            <ChevronRight />
          </Button>
        </div>
      </div>
      <div className="week-picker">
        {Array.from('一二三四五六日', (label, i) => {
          const date = dateShift(monday, i)
          const items = tasks.filter((t) => t.scheduled_date === date)
          return (
            <button
              key={date}
              type="button"
              title={date}
              aria-pressed={day === date}
              onClick={() => set(date)}
            >
              <small>周{label}</small>
              <b>{Number(date.slice(-2))}</b>
              <span>
                {items.length
                  ? items.filter((t) => t.status === 'done').length + '/' + items.length
                  : date === today
                    ? '今天'
                    : '·'}
              </span>
            </button>
          )
        })}
      </div>
    </section>
  )
}
function PlanList({ items }: { items: Plan[] }) {
  const [archived, show] = useState(false)
  const plans = items.filter((p) => archived === (p.status === 'archived'))
  return (
    <section className="panel stack">
      <div className="row between wrap">
        <h2>学习计划</h2>
        <label className="row">
          <input type="checkbox" checked={archived} onChange={() => show(!archived)} />
          查看已归档
        </label>
      </div>
      {!plans.length ? (
        <Empty
          icon={CalendarDays}
          title={archived ? '暂无归档' : '还没有进行中的计划'}
          hint={
            archived
              ? '归档的计划会保留生成时的依据和完成情况。'
              : '结合已就绪资料和每天的可用时间，生成日计划、周计划或阶段计划。'
          }
        />
      ) : (
        plans.map((p) => (
          <Link key={p.id} to={'/planning?plan=' + p.id} className="plan-link item-link row">
            <div className="flex-fill">
              <strong>{p.title}</strong>
              <small>
                {scopeNames[p.plan_scope]} · {p.start_date} 至 {p.end_date}
              </small>
            </div>
            <div>
              <b>{p.completion_rate}%</b>
              <progress value={p.completion_rate} max={100} />
            </div>
            <ChevronRight size={17} />
          </Link>
        ))
      )}
    </section>
  )
}
function Schedule({ today, timezone }: { today: string; timezone: string }) {
  const [params, set] = useSearchParams(),
    [dialog, show] = useState(false),
    [selected, choose] = useState<number | null>(null),
    [date, change] = useState<string>()
  const fromLink = params.get('day') || ''
  const day =
      date ||
      (/^\d{4}-\d{2}-\d{2}$/.test(fromLink) && !Number.isNaN(Date.parse(fromLink)) ? fromLink : today),
    plans = usePlans(),
    tasks = useTasks(),
    list = tasks.data ?? [],
    inPlans = params.get('tab') === 'plans'
  function bind(id: number) {
    choose(id)
    document.getElementById('focus')?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }
  const visible = list.filter((t) => t.scheduled_date === day)
  return (
    <div className="page scroll">
      <div className="page-inner">
        <div className="page-head">
          <div>
            <h1>计划与专注</h1>
            <p>按日安排学习，跟踪任务进度和专注时间。</p>
          </div>
          <Button onClick={() => show(true)}>
            <Sparkles />
            生成计划
          </Button>
        </div>
        <div className="segments schedule-tabs">
          <button aria-pressed={!inPlans} onClick={() => set({})}>
            每日安排
          </button>
          <button aria-pressed={inPlans} onClick={() => set({ tab: 'plans' })}>
            我的计划
          </button>
        </div>
        {tasks.isPending || plans.isPending ? (
          <Loading />
        ) : tasks.error || plans.error ? (
          <Problem
            error={tasks.error || plans.error}
            retry={() => {
              void tasks.refetch()
              void plans.refetch()
            }}
          />
        ) : inPlans ? (
          <PlanList items={plans.data} />
        ) : (
          <div className="split-grid planning-grid">
            <div className="stack">
              <Calendar
                day={day}
                today={today}
                set={(next) => {
                  change(next)
                  choose(null)
                }}
                tasks={list}
              />
              <TaskList day={day} tasks={visible} plans={plans.data} choose={bind} />
              <StudyStats tasks={list} />
              <small>日程与统计按 {timezone} 计算，周一为一周的开始。</small>
            </div>
            <FocusPanel
              tasks={visible.concat(
                list.filter((t) => t.scheduled_date !== day && t.status === 'in_progress'),
              )}
              chosen={selected}
              choose={choose}
            />
          </div>
        )}
        {dialog && (
          <PlanDialog day={today} close={() => show(false)} open={(id) => set({ plan: String(id) })} />
        )}
      </div>
    </div>
  )
}
export default function Planning() {
  const clock = useClock()
  const [params] = useSearchParams()
  const id = Number(params.get('plan'))
  if (clock.isPending) return <Loading />
  if (clock.error) return <Problem error={clock.error} retry={clock.refetch} />
  return id ? (
    <PlanView id={id} day={clock.data.today} key={id} />
  ) : (
    <Schedule today={clock.data.today} timezone={clock.data.timezone} />
  )
}
