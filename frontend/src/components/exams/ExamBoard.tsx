import { useState } from 'react'
import { CalendarClock, ChevronRight, ChevronDown, BookOpen } from 'lucide-react'
import { useSchedule, type Exam, type EventStage } from '@/api/exams'
import { useMe } from '@/api/auth'
import { Empty, Loading, Problem } from '@/components/ui/common'
import { Sources } from './Sources'

function dateLabel(item: EventStage) {
  if (!item.start) return '见公告'
  if (!item.end || item.end === item.start) return item.start
  return (
    item.start +
    ' 至 ' +
    (item.end.slice(0, 4) === item.start.slice(0, 4) ? item.end.slice(5) : item.end)
  )
}
function ExamPanel({ exam }: { exam: Exam }) {
  const show = exam.timeline.find((s) => s.state === 'current')
  return (
    <article className="panel stack exam-panel">
      <header className="row between wrap">
        <div>
          <small>{exam.cycle}</small>
          <h2>{exam.exam_name}</h2>
        </div>
        <div className="exam-countdown">
          {exam.days_until !== null ? (
            <>
              <small>距离考试</small>
              <div>
                <b>{exam.days_until}</b> 天
              </div>
            </>
          ) : (
            <span className="tag-ok">{show?.stage === '考试' ? '考试进行中' : '下一场日期待公布'}</span>
          )}
        </div>
      </header>
      <p>{exam.description}</p>
      <div className="subject-list">
        <BookOpen size={16} />
        <span>{exam.subjects.join('、')}</span>
      </div>
      <ol className="exam-timeline">
        {exam.timeline.map((x) => (
          <li key={x.stage} className={x.state}>
            <div className="row">
              <b>{x.stage}</b>
              {x.state === 'current' && <span className="tag-ok">今日</span>}
            </div>
            <time>{dateLabel(x)}</time>
            <small>{x.note || (!x.start ? '暂无官方公开数据' : '')}</small>
          </li>
        ))}
      </ol>
      <Sources date={exam.checked_on} links={exam.official_links} />
    </article>
  )
}
export function ExamBoard() {
  const exams = useSchedule(),
    [code, select] = useState(''),
    profile = useMe().data?.profile
  const goal = profile?.target_exam_type
  if (exams.isPending) return <Loading />
  if (exams.error) return <Problem error={exams.error} retry={exams.refetch} />
  const items = exams.data.items
  const match = goal
    ? items.find((i) =>
        [i.exam_name, i.description, ...i.subjects, ...i.timeline.map((t) => t.note)].some((s) =>
          s?.includes(goal),
        ),
      )
    : null
  const active = items.find((i) => i.exam_code === code) || match || items[0]
  if (!active)
    return (
      <Empty
        icon={CalendarClock}
        title="还没有核对过的考试公告"
        hint="导入官方日程后，可在这里查看时间线和倒计时。"
      />
    )
  return (
    <div className="exam-columns">
      <div className="panel exam-list">
        <div className="row between">
          <h3>考试日程</h3>
          <small>{exams.data.today}</small>
        </div>
        {items.map((i) => (
          <button key={i.id} onClick={() => select(i.exam_code)} aria-pressed={i.id === active.id}>
            <div>
              <b>{i.exam_name}</b>
              <small>{i.cycle}</small>
            </div>
            {i.id === active.id ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
          </button>
        ))}
      </div>
      <ExamPanel exam={active} />
    </div>
  )
}
