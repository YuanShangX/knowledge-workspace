import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'
import { toast } from 'sonner'
import { Download } from 'lucide-react'
import { api } from '@/api/client'
import { refreshNoteMetadata } from '@/api/notes'
import {
  type Entry,
  type FolderID,
  entryName,
  entryURL,
  parent,
  refreshLibrary,
  trail,
  useLibrary,
  downloadURL,
  sizeLabel,
  statusText,
} from '@/api/library'
import { Button } from '@/components/ui/button'
import { Modal, Problem } from '@/components/ui/common'
import { useFiles } from './LibraryProvider'
export type Operation =
  { kind: 'create'; folder: FolderID } | { kind: 'rename' | 'move' | 'delete' | 'info'; entry: Entry }
const titles = {
  create: '新建文件夹',
  rename: '重命名',
  move: '移动到',
  delete: '确认删除',
  info: '文件信息',
}
export function FolderSelect({
  value,
  onChange,
  exclude,
}: {
  value: FolderID
  onChange: (v: FolderID) => void
  exclude?: number
}) {
  const folders = useLibrary().data?.folders || []
  return (
    <select
      aria-label="选择文件夹"
      value={value ?? ''}
      onChange={(e) => onChange(Number(e.target.value) || null)}
    >
      <option value="">全部资料（根目录）</option>
      {folders.map((f) => {
        const path = trail(folders, f.id)
        return path.some((p) => p.id === exclude) ? null : (
          <option key={f.id} value={f.id}>
            {path.map((x) => x.name).join(' / ')}
          </option>
        )
      })}
    </select>
  )
}
export function EntryDialog({ op, close }: { op: Operation; close: () => void }) {
  const { current, go } = useFiles()
  const folders = useLibrary().data?.folders || []
  const item = 'entry' in op ? op.entry : null
  const original = item ? entryName(item) : ''
  const suffix =
    op.kind === 'rename' && item && 'file_type' in item ? original.slice(original.lastIndexOf('.')) : ''
  const [name, setName] = useState(suffix ? original.slice(0, -suffix.length) : original)
  const [folder, setFolder] = useState<FolderID>(op.kind === 'create' ? op.folder : parent(op.entry))
  const change = useMutation({
    mutationFn: async () => {
      if (op.kind === 'create') await api.post('/folders', { name, parent_id: folder })
      else {
        const e = op.entry,
          url = entryURL(e)
        if (op.kind === 'delete') await api.delete(url)
        if (op.kind === 'rename') {
          if ('name' in e) await api.patch(url, { name })
          else {
            const entered = name.trim()
            const stem =
              entered.toLowerCase().endsWith(suffix.toLowerCase()) && entered + suffix !== original
                ? entered.slice(0, -suffix.length).trimEnd()
                : entered
            if (!stem) throw Error('请输入文件名称')
            await api.patch(url, { file_name: stem + suffix })
          }
        }
        if (op.kind === 'move')
          await api.patch(url, 'name' in e ? { parent_id: folder } : { folder_id: folder })
      }
    },
    onSuccess: () => {
      if (
        op.kind === 'delete' &&
        'name' in op.entry &&
        trail(folders, current).some((f) => f.id === op.entry.id)
      )
        go(op.entry.parent_id)
      if (
        op.kind === 'delete' ||
        ((op.kind === 'rename' || op.kind === 'move') && 'note_id' in op.entry && op.entry.note_id)
      )
        refreshNoteMetadata()
      void refreshLibrary()
      toast.success(op.kind === 'delete' ? '已删除' : '已保存')
      close()
    },
  })
  if (op.kind === 'info' && item && 'file_name' in item)
    return (
      <Modal open title={name} onClose={close}>
        <p>
          {sizeLabel(item.file_size)} · {item.is_indexed ? statusText[item.parse_status] : '仅阅读'}
          {item.page_count ? ' · ' + item.page_count + ' 页' : ''}
        </p>
        {item.error_msg && <Problem error={new Error(item.error_msg)} />}
        <Button asChild>
          <a href={downloadURL(item)} download>
            <Download />
            下载原文件
          </a>
        </Button>
      </Modal>
    )
  return (
    <Modal open title={titles[op.kind]} onClose={close}>
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault()
          change.mutate()
        }}
      >
        {op.kind === 'delete' ? (
          <p>
            将永久删除「{name}」{'name' in op.entry ? '及其中的全部子目录、文件和笔记' : ''}
            ，此操作无法撤销。
          </p>
        ) : op.kind === 'move' ? (
          <FolderSelect
            exclude={'name' in op.entry ? op.entry.id : undefined}
            value={folder}
            onChange={setFolder}
          />
        ) : (
          <label className="field">
            名称
            <span className="row">
              <input
                className="flex-fill"
                aria-label="名称"
                required
                maxLength={255}
                autoFocus
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="输入名称"
                onFocus={(e) => e.target.select()}
              />
              {suffix && (
                <span className="muted" aria-hidden="true">
                  {suffix}
                </span>
              )}
            </span>
          </label>
        )}
        {change.isError && <Problem error={change.error} />}
        <div className="actions">
          <Button variant="outline" onClick={close}>
            取消
          </Button>
          <Button
            type="submit"
            busy={change.isPending}
            variant={op.kind === 'delete' ? 'danger' : 'default'}
          >
            {op.kind === 'delete' ? '永久删除' : op.kind === 'move' ? '移动' : '确定'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
