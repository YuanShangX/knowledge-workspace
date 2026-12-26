import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Sparkles } from 'lucide-react'
import { api } from '@/api/client'
import { useKnowledge } from '@/api/knowledge'
import { isReady } from '@/api/library'
import { noSources, useSourceSelection } from '@/api/sources'
import { kinds, levels, refreshPractice, type Kind, type Question } from '@/api/practice'
import { SourcesPicker } from '@/components/folder-tree/Sources'
import { PointSelect } from '@/components/knowledge/PointForm'
import { Button } from '@/components/ui/button'
import { Modal, Problem } from '@/components/ui/common'

type Created = { questions: Question[]; paper_id: number | null }
export function GenerateDialog({
  initial,
  paper,
  close,
  openResult,
}: {
  initial: number | null
  paper: boolean
  close: () => void
  openResult: (created: Created) => void
}) {
  const { data: points = [] } = useKnowledge()
  const [id, setId] = useState(initial),
    [exam, setExam] = useState(paper),
    [types, choose] = useState<Kind[]>(['single']),
    [count, change] = useState(paper ? 5 : 1)
  const sources = useSourceSelection()
  const {
    selected,
    library: { data },
  } = sources
  const [title, name] = useState('')
  const point = points.find((p) => p.id === id)
  const linked = data?.documents.filter((d) => point?.related_doc_ids.includes(d.id) && isReady(d)) ?? []
  const post = useMutation({
    mutationFn: async (form: FormData) => {
      const chosen = selected ? sources.value : { ...noSources, document_ids: linked.map((d) => d.id) }
      const result = await api.post<Created>(
        '/practice/generate',
        {
          ...chosen,
          title: title.trim() || point?.name,
          subject: point?.subject || null,
          knowledge_point_id: id,
          question_types: types,
          count,
          difficulty: form.get('difficulty'),
          paper: exam,
        },
        { timeout: 420000 },
      )
      return result.data
    },
    onSuccess: async (res) => {
      await refreshPractice()
      openResult(res)
    },
  })
  function toggle(kind: Kind) {
    const next = types.includes(kind) ? types.filter((k) => k !== kind) : [...types, kind]
    choose(next)
    change(Math.max(next.length, count))
  }
  return (
    <Modal
      title="智能出题"
      open
      wide
      onClose={() => {
        if (!post.isPending) close()
      }}
    >
      <form
        onSubmit={(e) => {
          e.preventDefault()
          post.mutate(new FormData(e.currentTarget))
        }}
        className="stack"
      >
        <fieldset disabled={post.isPending} className="stack">
          <div className="segments">
            <button type="button" aria-pressed={!exam} onClick={() => setExam(false)}>
              逐题练习
            </button>
            <button type="button" aria-pressed={exam} onClick={() => setExam(true)}>
              整卷测试
            </button>
          </div>
          <div className="form-grid">
            <PointSelect value={id} set={setId} />
            <label className="field">
              {exam ? '试卷标题' : '练习主题'}
              <input
                required={!point}
                value={title}
                placeholder={point?.name || '输入本次练习的考点'}
                maxLength={255}
                onChange={(e) => name(e.target.value)}
              />
            </label>
            <label className="field">
              难度
              <select name="difficulty" defaultValue="medium">
                {Object.entries(levels).map(([key, label]) => (
                  <option key={key} value={key}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label className="field">
              题目数量
              <input
                type="number"
                value={count || ''}
                min={Math.max(types.length, 1)}
                max={20}
                required
                onChange={(e) => change(Number(e.target.value))}
              />
            </label>
          </div>
          <div className="row wrap">
            <strong>题型</strong>
            {(Object.keys(kinds) as Kind[]).map((key) => (
              <button
                key={key}
                className="chip"
                type="button"
                onClick={() => toggle(key)}
                aria-pressed={types.includes(key)}
              >
                {kinds[key]}
              </button>
            ))}
          </div>
          <div>
            <h3>参考资料</h3>
            <small>
              {linked.length && !selected
                ? '将使用知识点关联的 ' + linked.length + ' 份已就绪资料，也可以在下方另选范围。'
                : '请选取目录、已就绪文档或笔记，出题时会优先检索相关片段。'}
            </small>
          </div>
          <SourcesPicker {...sources} />
        </fieldset>
        {post.isError && <Problem error={post.error} />}
        <div className="row between wrap">
          <small>
            {post.isPending
              ? '正在检索资料、生成题目并校验答案，请稍候…'
              : exam
                ? '全卷 100 分，交卷后统一查看解析。'
                : '一次生成的练习都将存入个人题库。'}
          </small>
          <Button
            type="submit"
            busy={post.isPending}
            disabled={
              sources.blocked ||
              !types.length ||
              (!selected && !linked.length) ||
              (!point && !title.trim())
            }
          >
            <Sparkles />
            {exam ? '生成试卷' : '生成练习'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
