import { Link } from 'react-router'
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { toast } from 'sonner'
import { Check, ChevronRight, FileText, Network, Pencil, Plus, Sparkles, Trash2 } from 'lucide-react'
import { api } from '@/api/client'
import { pointPath, refreshPoints, useKnowledge, type Point } from '@/api/knowledge'
import { useLibrary } from '@/api/library'
import { useFiles } from '@/components/folder-tree/LibraryProvider'
import { PointForm, ExtractDialog } from '@/components/knowledge/PointForm'
import { Button } from '@/components/ui/button'
import { Empty, Loading, Problem, Modal } from '@/components/ui/common'
import { dateTime } from '@/lib/utils'
import '@/styles/knowledge.css'

function Branch({
  all,
  parent,
  active,
  onClick,
}: {
  all: Point[]
  parent: number | null
  active?: number
  onClick: (id: number) => void
}) {
  const [folded, fold] = useState<number[]>([])
  return (
    <>
      {all
        .filter((p) => p.parent_id === parent)
        .map((p) => {
          const has = all.some((c) => c.parent_id === p.id)
          return (
            <div key={p.id} className="branch">
              <div className={'branch-row' + (active === p.id ? ' selected' : '')}>
                {has ? (
                  <button
                    aria-label="展开或折叠"
                    aria-expanded={!folded.includes(p.id)}
                    onClick={() =>
                      fold(
                        folded.includes(p.id) ? folded.filter((id) => id !== p.id) : [...folded, p.id],
                      )
                    }
                  >
                    <ChevronRight size={15} />
                  </button>
                ) : (
                  <span />
                )}
                <button className="row between flex-fill" onClick={() => onClick(p.id)}>
                  <span className="truncate">{p.name}</span>
                  <small>{p.mastery_score === null ? '待测' : p.mastery_score + '%'}</small>
                </button>
              </div>
              {has && !folded.includes(p.id) && (
                <Branch all={all} active={active} parent={p.id} onClick={onClick} />
              )}
            </div>
          )
        })}
    </>
  )
}
export default function Knowledge() {
  const { data: all = [], error, isPending, refetch } = useKnowledge()
  const [selection, set] = useState<number>(),
    [form, show] = useState(''),
    [weak, filter] = useState(false)
  const { data } = useLibrary()
  const { open } = useFiles()
  const p = all.find((p) => p.id === selection) ?? all[0]
  const mutate = useMutation({
    mutationFn: async (action: string) =>
      action === 'delete'
        ? api.delete('/knowledge/' + p.id)
        : api.post('/knowledge/' + p.id + '/' + action, null, { timeout: 150000 }),
    onSuccess: () => {
      void refreshPoints()
      show('')
      toast.success('知识状态已更新')
    },
  })
  const close = () => show('')
  const tested = all.filter((p) => p.mastery_score !== null)
  const low = tested
    .filter((p) => p.mastery_score! < 60)
    .sort((a, b) => a.mastery_score! - b.mastery_score!)
  if (isPending) return <Loading />
  if (error) return <Problem error={error} retry={refetch} />
  return (
    <div className="page scroll">
      <div className="page-inner">
        <div className="page-head">
          <div>
            <h1>知识图谱</h1>
            <p>
              {all.length} 个知识点 · {tested.length} 个已练习 · {low.length} 个需要巩固
            </p>
          </div>
          <div className="row wrap">
            <Button variant="outline" onClick={() => show('extract')}>
              <Sparkles />
              从资料提取
            </Button>
            <Button onClick={() => show('add')}>
              <Plus />
              新建知识点
            </Button>
          </div>
        </div>
        {!p ? (
          <section className="panel">
            <Empty
              title="建立你的第一棵知识树"
              icon={Network}
              hint="从已就绪的教材提取大纲，或手动创建知识点。做题和批改记录会更新掌握度。"
            />
          </section>
        ) : (
          <div className="split-grid knowledge-grid">
            <section className="panel stack">
              <div className="segments">
                <button onClick={() => filter(false)} aria-pressed={!weak}>
                  知识点树
                </button>
                <button onClick={() => filter(true)} aria-pressed={weak}>
                  薄弱点
                </button>
              </div>
              {weak ? (
                low.length ? (
                  low.map((item) => (
                    <button key={item.id} className="row between item-link" onClick={() => set(item.id)}>
                      {item.name}
                      <small>{item.mastery_score}%</small>
                    </button>
                  ))
                ) : (
                  <p className="muted">暂无掌握度低于 60% 的已测知识点。</p>
                )
              ) : (
                <div className="point-tree">
                  <Branch all={all} active={p.id} parent={null} onClick={set} />
                </div>
              )}
            </section>
            <section className="panel stack">
              <div className="row between wrap">
                <small>
                  {pointPath(all, p.id)
                    .map((n) => n.name)
                    .join(' / ')}
                </small>
                <div className="row">
                  <Button variant="ghost" size="sm" onClick={() => show('child')}>
                    <Plus />
                    子知识点
                  </Button>
                  <Button title="编辑知识点" variant="ghost" size="icon" onClick={() => show('edit')}>
                    <Pencil />
                  </Button>
                  <Button title="删除知识点" variant="ghost" size="icon" onClick={() => show('delete')}>
                    <Trash2 />
                  </Button>
                </div>
              </div>
              <div>
                <h2>{p.name}</h2>
                <small>{p.subject}</small>
              </div>
              {p.description && <p>{p.description}</p>}
              <div className="mastery">
                <div className="row between">
                  <strong>掌握度</strong>
                  <b>{p.mastery_score === null ? '尚未练习' : p.mastery_score + '%'}</b>
                </div>
                <progress max={100} value={p.mastery_score ?? 0} />
                <p>
                  累计作答 {p.practice_count} 次 · 错误 {p.wrong_count} 次
                </p>
                <small>
                  首题按得分率计分。之后每次保留历史分数的 70%，加上本次得分率的
                  30%。手动复习只记录时间。
                </small>
              </div>
              <small>
                最近学习 {p.last_studied_at ? dateTime(p.last_studied_at) : '暂无'}　最近复习{' '}
                {p.last_reviewed_at ? dateTime(p.last_reviewed_at) : '暂无'}
              </small>
              <div className="row wrap">
                <Button
                  variant="outline"
                  disabled={mutate.isPending}
                  onClick={() => mutate.mutate('review')}
                >
                  <Check />
                  记录复习
                </Button>
                <Button
                  variant="soft"
                  disabled={!p.practice_count}
                  busy={mutate.isPending && mutate.variables === 'assess'}
                  onClick={() => mutate.mutate('assess')}
                >
                  <Sparkles />
                  分析薄弱点
                </Button>
              </div>
              <Button variant="outline" asChild>
                <Link to={'/practice?point=' + p.id}>围绕这个知识点出题</Link>
              </Button>
              {mutate.error && <Problem error={mutate.error} />}
              {p.ai_evaluation && <p className="mastery">{p.ai_evaluation}</p>}
              <h3>关联资料</h3>
              {p.related_doc_ids.length ? (
                data?.documents
                  .filter((d) => p.related_doc_ids.includes(d.id))
                  .map((d) => (
                    <button key={d.id} className="item-link row" onClick={() => open(d)}>
                      <FileText size={16} />
                      {d.file_name}
                    </button>
                  ))
              ) : (
                <small>编辑知识点可以关联文档或笔记。</small>
              )}
            </section>
          </div>
        )}
        {['add', 'edit', 'child'].includes(form) && (
          <PointForm
            initial={form === 'edit' ? p : undefined}
            parent={form === 'child' ? p : undefined}
            close={close}
            onSaved={set}
          />
        )}
        {form === 'extract' && <ExtractDialog close={close} onSaved={set} />}
        {form === 'delete' && p && (
          <Modal
            title="删除知识点"
            description={'删除「' + p.name + '」及其掌握度记录，子知识点将移到顶层。'}
            open
            onClose={close}
          >
            <div className="actions">
              <Button variant="outline" onClick={close}>
                取消
              </Button>
              <Button variant="danger" busy={mutate.isPending} onClick={() => mutate.mutate('delete')}>
                确认删除
              </Button>
            </div>
          </Modal>
        )}
      </div>
    </div>
  )
}
