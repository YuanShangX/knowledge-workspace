import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'
import { ArrowLeft, Check, ChevronRight } from 'lucide-react'
import { useMe } from '@/api/auth'
import { api, get, queries } from '@/api/client'
import { refreshPractice, type Mark, type Question, type Sheet } from '@/api/practice'
import { Button } from '@/components/ui/button'
import { Loading, Problem, Modal } from '@/components/ui/common'
import { QuestionCard } from './QuestionCard'
import {
  clearSubmittedDraft,
  differentAnswers,
  emptyDraft,
  matchesAttempt,
  restoreDraft,
  storeDraft,
  type AnswerDraft,
} from './answerDraft'

export function AnswerView({ id, paper, next }: { id: number; paper: boolean; next: number[] }) {
  const uid = useMe().data?.id
  const url = '/practice/' + (paper ? 'papers/' : 'questions/') + id
  const queryKey = ['practice', url]
  const storageKey = 'zhi-answer:' + uid + url
  const [draft, setDraft] = useState(() => restoreDraft(storageKey)),
    [stored, setStored] = useState(true),
    [confirm, show] = useState(false),
    [review, view] = useState(false)
  const { answers } = draft
  const active = useRef(true)
  useEffect(() => {
    active.current = true
    return () => {
      active.current = false
    }
  }, [])
  const query = useQuery({
    queryKey,
    queryFn: () => get<Question | Sheet>(url),
    staleTime: 0,
    refetchOnWindowFocus: 'always',
    refetchInterval: (q) => (q.state.data?.grading ? 2500 : false),
  })
  const sheet = query.data && 'items' in query.data ? query.data : null
  const single = query.data && 'stem_md' in query.data ? query.data : null
  const rows =
    sheet?.items ??
    (single ? [{ ...single, score: 100, result: review ? (single.last_result ?? null) : null }] : [])
  const done = sheet?.status === 'completed' || (!!single?.last_result && review)
  const filled = rows.filter((row) => answers[row.id]?.trim()).length
  const differences = differentAnswers(draft, sheet)
  function remember(value: AnswerDraft) {
    setDraft(value)
    setStored(storeDraft(storageKey, value))
  }
  function change(key: number, answer: string) {
    remember({ answers: { ...answers, [key]: answer } })
  }
  const submit = useMutation({
    mutationFn: async () => {
      remember({ answers, submittingAfter: single?.last_result?.id ?? null })
      const payload = paper
        ? { answers: Object.fromEntries(rows.map((q) => [q.id, answers[q.id] ?? ''])) }
        : { answer: answers[id] ?? '', previous_attempt_id: single?.last_result?.id ?? null }
      return (await api.post<Sheet | Mark>(url + '/submit', payload, { timeout: 600000 })).data
    },
    onSuccess: (result) => {
      if (active.current) {
        queries.setQueryData(
          queryKey,
          paper ? result : { ...single, grading: false, last_result: result },
        )
        remember(emptyDraft)
        view(true)
        document.querySelector('.answer-page')?.scrollTo(0, 0)
      } else {
        clearSubmittedDraft(storageKey, { answers, submittingAfter: single?.last_result?.id ?? null })
      }
      void refreshPractice()
    },
    onError: () => queries.invalidateQueries({ queryKey }),
    onSettled: () => show(false),
  })
  const busy = submit.isPending || !!query.data?.grading
  const received = matchesAttempt(draft, id, single?.last_result)
  const settledPaper = sheet?.status === 'completed' && !differences.length
  useEffect(() => {
    if (busy || query.isFetching || query.isError || (!received && !settledPaper)) return
    if (received) view(true)
    if (draft !== emptyDraft) {
      setStored(storeDraft(storageKey, emptyDraft))
      setDraft(emptyDraft)
      void refreshPractice()
    }
    show(false)
  }, [busy, query.isFetching, query.isError, received, settledPaper, draft, storageKey])
  const back = '/practice?tab=' + (paper ? 'papers' : 'bank')
  return (
    <div className="page scroll answer-page">
      <div className="page-inner">
        <div className="page-head">
          <div>
            <Button variant="ghost" size="sm" asChild>
              <Link to={back}>
                <ArrowLeft />
                返回{paper ? '试卷列表' : '题库'}
              </Link>
            </Button>
            <h1>{sheet?.title ?? (paper ? '整卷测试' : '逐题练习')}</h1>
          </div>
          {done && (
            <Button asChild variant="outline">
              <Link to="/practice?tab=wrong">查看错题本</Link>
            </Button>
          )}
        </div>
        {query.isPending ? (
          <Loading />
        ) : query.error ? (
          <Problem error={query.error} retry={query.refetch} />
        ) : (
          <div className="answer-layout">
            <div className="stack">
              {rows.map((q, i) => (
                <QuestionCard
                  key={q.id}
                  q={q}
                  index={i}
                  full={q.score}
                  result={q.result}
                  answer={answers[q.id] ?? ''}
                  change={(v) => change(q.id, v)}
                  busy={busy}
                />
              ))}
            </div>
            <aside className="panel stack answer-nav">
              <h2>{done ? '本次成绩' : '答题卡'}</h2>
              {done ? (
                <div className="sheet-score">
                  <b>{sheet?.obtained_score ?? single?.last_result?.score}</b> /{' '}
                  {sheet?.total_score ?? 100} 分
                </div>
              ) : (
                <>
                  <small>
                    已作答 {filled} / {rows.length} 题
                  </small>
                  <progress max={rows.length} value={filled} />
                </>
              )}
              {sheet && (
                <div className="question-links">
                  {rows.map((q, i) => (
                    <button
                      key={q.id}
                      className={
                        q.result
                          ? q.result.is_correct
                            ? 'good'
                            : 'bad'
                          : answers[q.id]?.trim()
                            ? 'filled'
                            : ''
                      }
                      onClick={() =>
                        document
                          .getElementById('q-' + q.id)
                          ?.scrollIntoView({ block: 'start', behavior: 'smooth' })
                      }
                    >
                      {i + 1}
                    </button>
                  ))}
                </div>
              )}
              {!done && (
                <small>
                  {stored ? '答案会暂存在当前标签页。' : '无法暂存答案，请勿刷新页面。'}
                  {paper ? '交卷后不能更改，未答题计 0 分。' : '答错后将自动加入错题本。'}
                </small>
              )}
              {differences.length > 0 && (
                <div className="stack">
                  <details className="answer-differences">
                    <summary>已交卷，查看本页不同的草稿答案</summary>
                    {differences.map((row) => (
                      <p key={row.number}>
                        第 {row.number} 题　{row.answer}
                      </p>
                    ))}
                  </details>
                  <Button variant="outline" size="sm" onClick={() => remember(emptyDraft)}>
                    清除本页草稿
                  </Button>
                </div>
              )}
              {submit.isError && !done && !busy && (
                <Problem error={submit.error} retry={query.refetch} />
              )}
              {busy && <small role="status">正在判分，返回本页会自动查询成绩，请勿重复提交。</small>}
              {!done && (
                <Button
                  busy={busy}
                  disabled={query.isFetching || (!paper && !filled)}
                  onClick={() => (paper ? show(true) : submit.mutate())}
                >
                  <Check />
                  {busy ? '正在判分' : paper ? '提交试卷' : '提交答案'}
                </Button>
              )}
              {single?.last_result && (
                <Button
                  variant="outline"
                  disabled={busy}
                  onClick={() => {
                    submit.reset()
                    view(!review)
                  }}
                >
                  {review ? '再练一次' : '查看上次解析'}
                </Button>
              )}
              {done && next.length > 0 && (
                <Button asChild>
                  <Link to={'/practice?question=' + next[0] + '&next=' + next.slice(1).join(',')}>
                    下一题
                    <ChevronRight />
                  </Link>
                </Button>
              )}
            </aside>
          </div>
        )}
        {confirm && !done && (
          <Modal
            title="确认交卷"
            open
            description={
              filled < rows.length
                ? '还有 ' + (rows.length - filled) + ' 题未作答，交卷后这些题目将计 0 分。'
                : '已完成全部题目，交卷后将统一判分并记录成绩。'
            }
            onClose={() => show(false)}
          >
            <div className="actions">
              <Button variant="outline" onClick={() => show(false)}>
                继续检查
              </Button>
              <Button busy={busy} disabled={query.isFetching} onClick={() => submit.mutate()}>
                {busy ? '正在判分…' : '确认提交'}
              </Button>
            </div>
          </Modal>
        )}
      </div>
    </div>
  )
}
