import { useState } from 'react'
import { Link, useSearchParams } from 'react-router'
import { useQuery } from '@tanstack/react-query'
import { ChevronRight, ClipboardList, FileCheck2, Sparkles } from 'lucide-react'
import { get } from '@/api/client'
import { type Bank, kinds, levels } from '@/api/practice'
import { useKnowledge } from '@/api/knowledge'
import { PointSelect } from '@/components/knowledge/PointForm'
import { GenerateDialog } from '@/components/practice/GenerateDialog'
import { AnswerView } from '@/components/practice/AnswerView'
import { WrongBook } from '@/components/practice/WrongBook'
import { Button } from '@/components/ui/button'
import { Loading, Problem, Empty } from '@/components/ui/common'
import { dateTime } from '@/lib/utils'
import '@/styles/practice.css'

function BankView({ paper }: { paper: boolean }) {
  const { data, error, refetch, isPending } = useQuery({
    queryKey: ['practice', 'bank'],
    queryFn: () => get<Bank>('/practice'),
  })
  const [point, select] = useState<number | null>(null),
    [type, pick] = useState('')
  const { data: points = [] } = useKnowledge()
  if (isPending) return <Loading />
  if (error) return <Problem error={error} retry={refetch} />
  if (paper)
    return data.papers.length ? (
      <div className="paper-grid">
        {data.papers.map((p) => (
          <Link key={p.id} className="panel stack paper-card" to={'/practice?paper=' + p.id}>
            <div className="row between">
              <FileCheck2 size={22} />
              <small>{dateTime(p.created_at)}</small>
            </div>
            <div>
              <h2>{p.title}</h2>
              <small>
                {p.subject && p.subject + ' · '}
                {p.count} 道题 · 总分 {p.total_score} 分
              </small>
            </div>
            <strong className="row between">
              {p.status === 'draft' ? '开始答题' : '成绩 ' + p.obtained_score + ' 分'}
              <ChevronRight size={16} />
            </strong>
          </Link>
        ))}
      </div>
    ) : (
      <Empty
        title="还没有试卷"
        icon={FileCheck2}
        hint="选择智能出题中的整卷测试，为一次综合练习生成试卷。"
      />
    )
  const rows = data.questions.filter(
    (q) => (!type || q.question_type === type) && (!point || point === q.knowledge_point_id),
  )
  return (
    <div className="panel stack">
      <div className="row between wrap">
        <div className="row wrap">
          <PointSelect value={point} set={select} empty="全部知识点" />
          <label className="field">
            题型
            <select value={type} onChange={(e) => pick(e.target.value)}>
              <option value="">全部题型</option>
              {Object.entries(kinds).map(([k, name]) => (
                <option key={k} value={k}>
                  {name}
                </option>
              ))}
            </select>
          </label>
        </div>
        <small>{rows.length} 道可练习</small>
      </div>
      {rows.length ? (
        <div className="bank-list">
          {rows.map((q) => (
            <Link key={q.id} className="row item-link" to={'/practice?question=' + q.id}>
              <span className="flex-fill">
                <small>
                  {kinds[q.question_type]} · {levels[q.difficulty]} ·{' '}
                  {points.find((p) => p.id === q.knowledge_point_id)?.name || '未关联知识点'}
                </small>
                <strong>{q.stem_md}</strong>
              </span>
              <small>{q.attempts ? '已练 ' + q.attempts + ' 次' : '未练习'}</small>
              <ChevronRight size={17} />
            </Link>
          ))}
        </div>
      ) : (
        <Empty
          title="当前范围还没有练习"
          icon={ClipboardList}
          hint="从课程资料生成练习，或尝试不同的筛选条件。试卷中的题目会在交卷后加入这里。"
        />
      )}
    </div>
  )
}
export default function Practice() {
  const [params, set] = useSearchParams(),
    [show, open] = useState(!!params.get('point'))
  const tab = params.get('tab') || 'bank',
    id = Number(params.get('question') || params.get('paper'))
  if (id)
    return (
      <AnswerView
        key={params.toString()}
        id={id}
        paper={params.has('paper')}
        next={(params.get('next') || '').split(',').map(Number).filter(Boolean)}
      />
    )
  return (
    <div className="page scroll">
      <div className="page-inner">
        <div className="page-head">
          <div>
            <h1>练习中心</h1>
            <p>从课本到测试，把每次作答变成下一次复习的依据。</p>
          </div>
          <Button onClick={() => open(true)}>
            <Sparkles />
            智能出题
          </Button>
        </div>
        <div className="segments practice-tabs">
          {[
            ['bank', '个人题库'],
            ['papers', '测试卷'],
            ['wrong', '错题本'],
          ].map(([key, label]) => (
            <button key={key} aria-pressed={key === tab} onClick={() => set({ tab: key })}>
              {label}
            </button>
          ))}
        </div>
        {tab === 'wrong' ? <WrongBook /> : <BankView paper={tab === 'papers'} />}
        {show && (
          <GenerateDialog
            initial={Number(params.get('point')) || null}
            paper={tab === 'papers'}
            close={() => {
              open(false)
              if (params.has('point')) set({ tab }, { replace: true })
            }}
            openResult={(r) => {
              open(false)
              set(
                r.paper_id
                  ? { paper: String(r.paper_id) }
                  : {
                      question: String(r.questions[0].id),
                      next: r.questions
                        .slice(1)
                        .map((q) => q.id)
                        .join(','),
                    },
              )
            }}
          />
        )}
      </div>
    </div>
  )
}
