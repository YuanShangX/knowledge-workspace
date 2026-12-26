import { CheckCircle2, CircleX } from 'lucide-react'
import { kinds, labelOf, levels, type Question, type Mark } from '@/api/practice'
import Markdown from '@/components/ui/Markdown'

interface Props {
  q: Question
  index: number
  answer: string
  change: (v: string) => void
  result: Mark | null
  full: number
  busy: boolean
}
export function QuestionCard({ q, index, answer, change, result, full, busy }: Props) {
  const judge = q.question_type === 'judge',
    multi = q.question_type === 'multiple'
  const options = judge ? ['正确', '错误'] : q.options
  const value = result?.answer ?? answer
  function choose(label: string) {
    change(
      !multi
        ? label
        : value.includes(label)
          ? value.replace(label, '')
          : [...value, label].sort().join(''),
    )
  }
  return (
    <section id={'q-' + q.id} className="panel stack question-card">
      <header className="row between wrap">
        <strong>
          {index + 1}. {kinds[q.question_type]} <small>· {levels[q.difficulty]}</small>
        </strong>
        <small>{full} 分</small>
      </header>
      <Markdown text={q.stem_md} />
      {options.length ? (
        <div className="answer-options">
          {options.map((text, i) => {
            const letter = judge ? text : labelOf(i)
            const checked = multi ? value.includes(letter) : value === letter
            const expected = multi
              ? result?.correct_answer.includes(letter)
              : result?.correct_answer === letter
            const style = expected ? 'chosen' : checked ? (result ? 'missed' : 'chosen') : ''
            return (
              <label key={letter} className={style}>
                <input
                  type={multi ? 'checkbox' : 'radio'}
                  checked={checked}
                  name={'question-' + q.id}
                  disabled={!!result || busy}
                  onChange={() => choose(letter)}
                />
                {!judge && <strong>{letter}</strong>}
                <Markdown text={text} />
                {expected ? (
                  <CheckCircle2 aria-label="正确选项" size={16} />
                ) : checked && result ? (
                  <CircleX aria-label="错误选项" size={16} />
                ) : null}
              </label>
            )
          })}
        </div>
      ) : (
        <label className="field">
          你的答案
          <textarea
            value={value}
            rows={5}
            maxLength={8000}
            placeholder="填写解题思路和结论…"
            disabled={!!result || busy}
            onChange={(e) => change(e.target.value)}
          />
        </label>
      )}
      {result && (
        <div className={'score-detail stack ' + (result.is_correct ? 'correct' : 'incorrect')}>
          <div className="row between">
            <strong className="row">
              {result.is_correct ? <CheckCircle2 size={18} /> : <CircleX size={18} />}
              {result.is_correct ? '回答正确' : result.answer ? '需要复习' : '未作答'}
            </strong>
            <b>
              {result.score} / {full} 分
            </b>
          </div>
          <div>
            <small>参考答案</small>
            <Markdown text={result.correct_answer} />
          </div>
          <div>
            <small>判分反馈</small>
            <Markdown text={result.feedback} />
          </div>
          {result.explanation_md && (
            <div>
              <small>详细解析</small>
              <Markdown text={result.explanation_md} />
            </div>
          )}
        </div>
      )}
    </section>
  )
}
