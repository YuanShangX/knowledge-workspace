import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api } from '@/api/client'
import { type Point, type Topic, useKnowledge, pointPath, refreshPoints } from '@/api/knowledge'
import { useLibrary, type FolderID } from '@/api/library'
import { Button } from '@/components/ui/button'
import { Modal, Problem } from '@/components/ui/common'
import { FolderSelect } from '@/components/folder-tree/EntryDialog'
import { useSourceSelection } from '@/api/sources'
import { SourcesPicker, toggleId } from '@/components/folder-tree/Sources'

export function PointSelect({
  value,
  set,
  exclude,
  label = '知识点',
  empty = '不指定',
}: {
  value: number | null
  set: (n: number | null) => void
  exclude?: number
  label?: string
  empty?: string
}) {
  const { data = [] } = useKnowledge()
  return (
    <label className="field">
      {label}
      <select value={value || ''} onChange={(e) => set(Number(e.target.value) || null)}>
        <option value="">{empty}</option>
        {data.map((p) => {
          const path = pointPath(data, p.id)
          return path.some((n) => n.id === exclude) ? null : (
            <option key={p.id} value={p.id}>
              {p.subject ? p.subject + ' · ' : ''}
              {path.map((n) => n.name).join(' / ')}
            </option>
          )
        })}
      </select>
    </label>
  )
}
export function PointForm({
  initial,
  parent,
  close,
  onSaved,
}: {
  initial?: Point
  parent?: Point
  close: () => void
  onSaved: (id: number) => void
}) {
  const { data } = useLibrary()
  const [pid, set] = useState(parent?.id ?? initial?.parent_id ?? null),
    [folder, place] = useState<FolderID>(initial?.folder_id ?? parent?.folder_id ?? null),
    [ids, choose] = useState(initial?.related_doc_ids ?? [])
  const save = useMutation({
    mutationFn: async (form: FormData) => {
      const input = {
        ...Object.fromEntries(form),
        folder_id: folder,
        parent_id: pid,
        related_doc_ids: ids,
      }
      return (
        initial ? await api.put('/knowledge/' + initial.id, input) : await api.post('/knowledge', input)
      ).data
    },
    onSuccess: async (result) => {
      await refreshPoints()
      onSaved(result.id)
      toast.success('知识点已保存')
      close()
    },
  })
  return (
    <Modal open title={initial ? '编辑知识点' : '新建知识点'} onClose={close} wide>
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault()
          save.mutate(new FormData(e.currentTarget))
        }}
      >
        <div className="form-grid">
          <label className="field">
            知识点名称
            <input name="name" required maxLength={255} autoFocus defaultValue={initial?.name} />
          </label>
          <label className="field">
            所属学科
            <input
              name="subject"
              maxLength={128}
              defaultValue={initial?.subject ?? parent?.subject ?? ''}
            />
          </label>
          <PointSelect
            label="上级知识点"
            empty="顶层知识点"
            value={pid}
            set={set}
            exclude={initial?.id}
          />
          <label className="field">
            资料目录
            <FolderSelect value={folder} onChange={place} />
          </label>
        </div>
        <label className="field">
          知识点说明
          <textarea name="description" maxLength={4000} defaultValue={initial?.description ?? ''} />
        </label>
        <strong>关联文档与笔记</strong>
        <div className="picker">
          {data?.documents.length ? (
            data.documents.map((d) => (
              <label key={d.id}>
                <input
                  type="checkbox"
                  checked={ids.includes(d.id)}
                  onChange={() => choose(toggleId(ids, d.id))}
                />
                {d.file_name}
              </label>
            ))
          ) : (
            <small>暂无可关联的资料</small>
          )}
        </div>
        {save.isError && <Problem error={save.error} />}
        <div className="actions">
          <Button type="submit" busy={save.isPending}>
            保存知识点
          </Button>
        </div>
      </form>
    </Modal>
  )
}
export function ExtractDialog({ close, onSaved }: { close: () => void; onSaved: (id: number) => void }) {
  const selection = useSourceSelection()
  const [subject, name] = useState(''),
    [pid, set] = useState<number | null>(null),
    [folder, place] = useState<FolderID>(null)
  const base = { subject, folder_id: folder, parent_id: pid }
  const extract = useMutation({
    mutationFn: async () =>
      (
        await api.post<{ topics: Topic[] }>(
          '/knowledge/extract',
          { ...selection.value, ...base },
          { timeout: 240000 },
        )
      ).data,
  })
  const save = useMutation({
    mutationFn: async () => (await api.post('/knowledge/import', { ...base, ...extract.data })).data,
    onSuccess: async (data) => {
      await refreshPoints()
      onSaved(data.ids[0])
      close()
      toast.success('知识点已导入')
    },
  })
  return (
    <Modal open wide title="从资料提取知识点" onClose={close}>
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault()
          if (extract.data) save.mutate()
          else extract.mutate()
        }}
      >
        {!extract.data ? (
          <>
            <label className="field">
              学科名称
              <input value={subject} required maxLength={128} onChange={(e) => name(e.target.value)} />
            </label>
            <div className="form-grid">
              <PointSelect value={pid} set={set} label="挂到哪个知识点下" empty="顶层知识点" />
              <label className="field">
                资料目录
                <FolderSelect value={folder} onChange={place} />
              </label>
            </div>
            <SourcesPicker {...selection} />
          </>
        ) : (
          <div className="stack">
            {extract.data.topics.map((t) => (
              <div key={t.name}>
                <strong>
                  {t.parent_name ? t.parent_name + ' / ' : ''}
                  {t.name}
                </strong>
                <p className="muted">{t.description}</p>
              </div>
            ))}
          </div>
        )}
        {extract.isError && <Problem error={extract.error} />}
        {save.isError && <Problem error={save.error} />}
        <div className="actions">
          {extract.data && (
            <Button variant="outline" onClick={() => extract.reset()}>
              重新选择
            </Button>
          )}
          <Button
            type="submit"
            busy={save.isPending || extract.isPending}
            disabled={!extract.data && (!selection.selected || selection.blocked)}
          >
            {extract.data ? '确认导入' : '提取大纲'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
