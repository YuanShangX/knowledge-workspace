import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Link } from 'react-router'
import { toast } from 'sonner'
import { BookCheck, Pencil } from 'lucide-react'
import { api } from '@/api/client'
import { useKnowledge } from '@/api/knowledge'
import { refreshPractice } from '@/api/practice'
import { judgments, refreshGrading, type Submission, type Marked, type Judgment } from '@/api/grading'
import { PointSelect } from '@/components/knowledge/PointForm'
import { Button } from '@/components/ui/button'
import { Modal, Problem } from '@/components/ui/common'
import Markdown from '@/components/ui/Markdown'

function ReviewForm({ job, item, close }: { job: Submission; item: Marked; close: () => void }) {
  const [point, set] = useState(item.knowledge_point_id),
    [judgment, change] = useState(item.judgment)
  const save = useMutation({
    mutationFn: async (data: FormData) =>
      api.patch('/grading/' + job.id + '/items/' + item.id, {
        ...Object.fromEntries(data),
        knowledge_point_id: point,
        judgment,
        error_type: judgment === 'correct' ? null : data.get('error_type'),
      }),
    onSuccess: async () => {
      await refreshGrading()
      close()
      toast.success('复核结果已保存')
    },
  })
  return (
    <Modal title={'复核第 ' + item.question_no + ' 题'} open wide onClose={close}>
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault()
          save.mutate(new FormData(e.currentTarget))
        }}
      >
        <div className="form-grid">
          <label className="field">
            判分结果
            <select value={judgment} onChange={(e) => change(e.target.value as Judgment)}>
              {Object.entries(judgments).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <PointSelect value={point} set={set} />
        </div>
        {judgment !== 'correct' && (
          <label className="field">
            错误原因
            <input name="error_type" required maxLength={64} defaultValue={item.error_type || ''} />
          </label>
        )}
        <label className="field">
          识别题干
          <textarea
            name="ocr_question_text"
            required
            maxLength={8000}
            defaultValue={item.ocr_question_text}
          />
        </label>
        <div className="form-grid">
          <label className="field">
            我的答案
            <textarea
              name="student_answer_text"
              maxLength={8000}
              defaultValue={item.student_answer_text}
            />
          </label>
          <label className="field">
            参考答案
            <textarea
              name="reference_answer"
              required
              maxLength={8000}
              defaultValue={item.reference_answer}
            />
          </label>
        </div>
        <label className="field">
          解题步骤
          <textarea
            name="detailed_explanation"
            required
            maxLength={8000}
            defaultValue={item.detailed_explanation}
          />
        </label>
        {save.isError && <Problem error={save.error} />}
        <div className="actions">
          <Button type="submit" busy={save.isPending}>
            确认复核
          </Button>
        </div>
      </form>
    </Modal>
  )
}
export function Explanation({ item, job }: { item: Marked; job: Submission }) {
  const [editing, show] = useState(false),
    { data: points = [] } = useKnowledge()
  const point = points.find((p) => p.id === item.knowledge_point_id)
  return (
    <section className="stack explanation">
      <div className="row between wrap">
        <h3>
          第 {item.question_no} 题 · {judgments[item.judgment]}
        </h3>
        {item.saved_to_wrong_book ? (
          <Link to="/practice?tab=wrong" className="tag-ok">
            已加入错题本
          </Link>
        ) : (
          <Button
            variant={item.needs_review ? 'default' : 'outline'}
            size="sm"
            onClick={() => show(true)}
          >
            <Pencil />
            复核与关联
          </Button>
        )}
      </div>
      <small>
        {item.needs_review ? '待人工复核 · ' : ''}置信度 {Math.round(item.confidence * 100)}% ·{' '}
        {point?.name ?? '尚未关联知识点'} {item.error_type ? ' · ' + item.error_type : ''}
      </small>
      <div>
        <small>题干</small>
        <Markdown text={item.ocr_question_text} />
      </div>
      <div>
        <small>你的答案</small>
        <Markdown text={item.student_answer_text || '未识别到作答'} />
      </div>
      <div>
        <small>参考答案</small>
        <Markdown text={item.reference_answer || '见解析'} />
      </div>
      <div>
        <small>逐题解析</small>
        <Markdown text={item.detailed_explanation} />
      </div>
      {editing && <ReviewForm job={job} item={item} close={() => show(false)} />}
    </section>
  )
}
export function ImportErrors({ job }: { job: Submission }) {
  const rows = job.items.filter((i) => i.judgment !== 'correct' && !i.saved_to_wrong_book)
  const [selection, set] = useState<number[] | null>(null)
  const save = useMutation({
    mutationFn: async () =>
      (
        await api.post<{ saved: number }>('/grading/' + job.id + '/wrong', {
          item_ids: selection,
          confirmed: true,
        })
      ).data,
    onSuccess: async (r) => {
      await Promise.all([refreshPractice(), refreshGrading()])
      set(null)
      toast.success('已导入 ' + r.saved + ' 道错题')
    },
  })
  if (!rows.length)
    return job.items.some((i) => i.saved_to_wrong_book) ? (
      <Button asChild variant="outline">
        <Link to="/practice?tab=wrong">查看错题本</Link>
      </Button>
    ) : null
  return (
    <>
      <Button onClick={() => set(rows.filter((i) => !i.needs_review).map((i) => i.id))}>
        <BookCheck />
        导入错题本
      </Button>
      {selection && (
        <Modal
          open
          title="确认导入错题"
          description="导入后将更新关联知识点的掌握度，并锁定这些题目的批改结果。低置信度题目请先复核。"
          onClose={() => set(null)}
        >
          <div className="picker">
            {rows.map((i) => (
              <label key={i.id}>
                <input
                  type="checkbox"
                  checked={selection.includes(i.id)}
                  disabled={i.needs_review}
                  onChange={() =>
                    set(
                      selection.includes(i.id)
                        ? selection.filter((k) => k !== i.id)
                        : [...selection, i.id],
                    )
                  }
                />
                <span>
                  {job.files[i.file_index].name} · P{i.page_no} · 第 {i.question_no} 题
                </span>
                <small>
                  {i.needs_review ? '请先复核' : !i.knowledge_point_id ? '无关联知识点' : i.error_type}
                </small>
              </label>
            ))}
          </div>
          {save.isError && <Problem error={save.error} />}
          <Button busy={save.isPending} disabled={!selection.length} onClick={() => save.mutate()}>
            确认导入 {selection.length} 道
          </Button>
        </Modal>
      )}
    </>
  )
}
