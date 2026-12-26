import { Link } from 'react-router'
import { BookOpenCheck, BrainCircuit, ChartNoAxesColumn, Timer, CheckCheck } from 'lucide-react'
import type { Evidence } from '@/api/learning'
import { duration } from '@/api/planning'

export function Metrics({ data: d }: { data: Evidence }) {
  const metrics = [
    {
      label: '平均掌握度',
      icon: BrainCircuit,
      main: d.average_mastery === null ? '未评估' : d.average_mastery + '%',
      hint: '已评估 ' + d.assessed_points + ' / ' + d.knowledge_points + ' 个知识点',
    },
    {
      label: '在线作答',
      icon: BookOpenCheck,
      main: d.practice_attempts + ' 次',
      hint: '满分 ' + d.fully_correct + ' 次',
    },
    {
      label: '任务完成率',
      icon: CheckCheck,
      main: d.tasks.rate === null ? '暂无任务' : d.tasks.rate + '%',
      hint: '已完成 ' + d.tasks.done + ' / ' + d.tasks.total + ' 项',
    },
    {
      label: '专注时长',
      icon: Timer,
      main: duration(d.focus_seconds),
      hint: '完成 ' + d.focus_completed + ' 个番茄钟',
    },
  ]
  return (
    <div className="insight-stats">
      {metrics.map(({ label, icon: Icon, main, hint }) => (
        <div className="panel" key={label}>
          <div className="row">
            <Icon size={17} />
            {label}
          </div>
          <b>{main}</b>
          <small>{hint}</small>
        </div>
      ))}
    </div>
  )
}
export function Distribution({ data: d }: { data: Evidence }) {
  return (
    <div className="insight-distribution">
      <section className="panel stack">
        <div className="row between">
          <h2 className="row">
            <BrainCircuit size={18} />
            掌握度分布
          </h2>
          <Link to="/knowledge">知识图谱</Link>
        </div>
        {d.lowest_mastery.length ? (
          <>
            {d.lowest_mastery.map((k, i) => (
              <div key={i} className="ability-row">
                <div className="row between">
                  <strong>{k.name}</strong>
                  <b>{k.mastery_score}%</b>
                </div>
                <progress value={k.mastery_score} max={100} aria-label={k.name} />
                <small>
                  {k.subject && k.subject + ' · '}累计练习 {k.practice_count} 次，失分 {k.wrong_count} 次
                </small>
              </div>
            ))}
            <small>按当前掌握度从低到高，最多显示 5 项。未练习的知识点不计入平均值。</small>
          </>
        ) : (
          <p className="muted">
            还没有已评估的知识点。完成关联练习或确认导入作业错题后，这里会显示掌握情况。
          </p>
        )}
      </section>
      <section className="panel stack">
        <div className="row between">
          <h2 className="row">
            <ChartNoAxesColumn size={18} />
            近期错因
          </h2>
          <Link to="/practice?tab=wrong">错题本</Link>
        </div>
        {d.top_error_types.length ? (
          <>
            <p>
              共 {d.wrong_questions} 道错题，{d.unresolved} 道待巩固
            </p>
            {d.top_error_types.map((t) => (
              <div className="ability-row error-kind" key={t.name}>
                <div className="row between">
                  <strong>{t.name}</strong>
                  <span>{t.count} 道</span>
                </div>
                <progress value={t.count} max={d.wrong_questions} aria-label={t.name} />
                <small>待巩固 {t.unresolved} 道</small>
              </div>
            ))}
            <small>按错题最近一次失分时间统计，展示数量最多的 5 类。重复失分的同一道题只计一次。</small>
          </>
        ) : (
          <p className="muted">所选时段内还没有错题记录。练习失分和已确认导入的作业错题会一起统计。</p>
        )}
      </section>
    </div>
  )
}
