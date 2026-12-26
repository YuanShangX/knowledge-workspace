import { createContext, useContext, useRef, useState, type ReactNode, type DragEvent } from 'react'
import { useMutation } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api, showError } from '@/api/client'
import { refreshNoteMetadata } from '@/api/notes'
import {
  type Entry,
  entryURL,
  type FolderID,
  refreshLibrary,
  type Doc,
  useLibrary,
  trail,
} from '@/api/library'
import { Button } from '@/components/ui/button'
import { Modal, Problem } from '@/components/ui/common'
import { droppedFiles, selectedFiles, type LocalFile } from './files'
import { EntryDialog, type Operation } from './EntryDialog'
import '@/styles/library.css'
import { useNavigate } from 'react-router'
import { useWorkspace } from '@/stores/workspace'
import { useChat } from '@/stores/chat'
import { useConversation } from '@/stores/conversation'
import { useEffect } from 'react'

interface LibraryActions {
  current: FolderID
  go: (id: FolderID) => void
  act: (op: Operation) => void
  open: (doc: Doc, page?: number) => void
  select: (dir: boolean, target?: FolderID) => void
  drop: (event: DragEvent, target: FolderID) => void
}
const Context = createContext<LibraryActions | null>(null)
export function useFiles() {
  const value = useContext(Context)
  if (!value) throw Error('资料库尚未载入')
  return value
}
export function LibraryProvider({ children }: { children: ReactNode }) {
  const navigate = useNavigate()
  useEffect(
    () => () => {
      useWorkspace.getState().reset()
      useChat.getState().reset()
      useConversation.getState().reset()
    },
    [],
  )
  function open(doc: Doc, page = 1) {
    go(doc.folder_id)
    if (doc.note_id) useWorkspace.getState().edit(doc.note_id)
    else useWorkspace.getState().openDocument(doc.id, page)
    navigate('/workspace')
  }
  const [current, go] = useState<FolderID>(null)
  const { data: library, isFetching, isError } = useLibrary()
  useEffect(() => {
    if (!library || isFetching || isError) return
    const { documentId, noteId, context, closeDocument, edit } = useWorkspace.getState()
    if (current && !library.folders.some((f) => f.id === current)) go(null)
    if (documentId && !library.documents.some((d) => d.id === documentId)) closeDocument()
    if (noteId && !library.documents.some((d) => d.note_id === noteId)) edit(null)
    if (context && !library.documents.some((d) => d.id === context.document_id))
      useWorkspace.setState({ context: null })
  }, [library, current, isFetching, isError])
  const [op, act] = useState<Operation | null>(null)
  const [batch, setBatch] = useState<{ files: LocalFile[]; target: FolderID } | null>(null)
  const input = useRef<HTMLInputElement>(null),
    directory = useRef<HTMLInputElement>(null),
    target = useRef<FolderID>(null)
  function select(dir: boolean, id: FolderID = current) {
    target.current = id
    ;(dir ? directory : input).current?.click()
  }
  function upload(files: LocalFile[], id: FolderID) {
    const valid = files.filter((f) => /\.(pdf|docx|md)$/i.test(f.file.name))
    if (!valid.length) {
      toast.error('请选择 PDF、DOCX 或 Markdown 文件')
      return
    }
    if (valid.length !== files.length)
      toast.info('已跳过 ' + (files.length - valid.length) + ' 个不支持的文件')
    setBatch({ files: valid, target: id })
  }
  function drop(event: DragEvent, id: FolderID) {
    event.preventDefault()
    event.stopPropagation()
    const from = event.dataTransfer.getData('application/x-zhi-entry')
    if (from) {
      if (!/^\/(folders|documents)\/\d+$/.test(from)) return
      api
        .patch(from, from.startsWith('/folders') ? { parent_id: id } : { folder_id: id })
        .then(() => {
          if (library?.documents.some((d) => d.note_id && entryURL(d) === from)) refreshNoteMetadata()
          void refreshLibrary()
          toast.success('已移动')
        })
        .catch(showError)
      return
    }
    droppedFiles(event.dataTransfer)
      .then((files) => upload(files, id))
      .catch(showError)
  }
  function chosen(el: HTMLInputElement) {
    if (el.files?.length) upload(selectedFiles(el.files), target.current)
    el.value = ''
  }
  return (
    <Context.Provider value={{ current, go, select, drop, act, open }}>
      {children}
      <input
        hidden
        ref={input}
        data-testid="files"
        type="file"
        accept=".pdf,.docx,.md"
        multiple
        onChange={(e) => chosen(e.target)}
      />
      <input
        hidden
        ref={(el) => {
          directory.current = el
          el?.setAttribute('webkitdirectory', '')
        }}
        data-testid="directory"
        type="file"
        multiple
        onChange={(e) => chosen(e.target)}
      />
      {op && <EntryDialog op={op} close={() => act(null)} />}
      {batch && <ImportDialog {...batch} close={() => setBatch(null)} />}
    </Context.Provider>
  )
}
export function dragProps(e: Entry) {
  return {
    draggable: true,
    onDragStart: (event: DragEvent) => {
      event.dataTransfer.setData('application/x-zhi-entry', entryURL(e))
      event.dataTransfer.effectAllowed = 'move'
    },
  }
}
function ImportDialog({
  files,
  target,
  close,
}: {
  files: LocalFile[]
  target: FolderID
  close: () => void
}) {
  const [indexed, toggle] = useState(true),
    [progress, update] = useState(0)
  const { data } = useLibrary()
  const destination =
    trail(data?.folders || [], target)
      .map((f) => f.name)
      .join(' / ') || '全部资料'
  const mutation = useMutation({
    mutationFn: async () => {
      const body = new FormData()
      for (const item of files) body.append('files', item.file, item.file.name)
      body.append('paths', JSON.stringify(files.map((item) => item.path)))
      if (target) body.append('folder_id', String(target))
      body.append('is_indexed', String(indexed))
      await api.post('/documents', body, {
        timeout: 300000,
        onUploadProgress: (p) => update(Math.round((p.progress || 0) * 100)),
      })
    },
    onSuccess: () => {
      void refreshLibrary()
      toast.success('已上传 ' + files.length + ' 份资料')
      close()
    },
  })
  return (
    <Modal
      open
      title={'上传 ' + files.length + ' 份资料'}
      onClose={() => {
        if (!mutation.isPending) close()
      }}
      description={'保存到「' + destination + '」'}
    >
      <div className="batch-list">
        {files.map((item, i) => (
          <p key={i}>{item.path}</p>
        ))}
      </div>
      <label className="row">
        <input
          type="checkbox"
          checked={indexed}
          onChange={(e) => toggle(e.target.checked)}
          disabled={mutation.isPending}
        />
        加入 AI 检索索引
      </label>
      {mutation.isPending && (
        <div>
          <progress max="100" value={progress} />
          <small>{progress < 100 ? '上传中 ' + progress + '%' : '正在校验文件'}</small>
        </div>
      )}
      {mutation.isError && <Problem error={mutation.error} />}
      <div className="actions">
        <Button disabled={mutation.isPending} variant="outline" onClick={close}>
          取消
        </Button>
        <Button busy={mutation.isPending} onClick={() => mutation.mutate()}>
          确认上传
        </Button>
      </div>
    </Modal>
  )
}
