import { useState, type ReactNode } from 'react'
import { ChevronRight, Files, FolderPlus, FolderUp, RefreshCw } from 'lucide-react'
import {
  type Doc,
  type Entry,
  entryName,
  trail,
  useLibrary,
  changeIndex,
  sizeLabel,
  statusText,
} from '@/api/library'
import { showError } from '@/api/client'
import { Empty, Loading, Problem } from '@/components/ui/common'
import { Button } from '@/components/ui/button'
import { EntryMenu, FileIcon, UploadButton } from '@/components/folder-tree/EntryMenu'
import { Tree } from '@/components/folder-tree/Tree'
import { dragProps, useFiles } from '@/components/folder-tree/LibraryProvider'
import { dateTime } from '@/lib/utils'
import { NewNote } from '@/components/note-editor/NewNote'
import { ContentSearch } from '@/components/folder-tree/Search'

export function Library() {
  return (
    <div className="library-layout">
      <Tree />
      <LibraryList
        extra={
          <>
            <ContentSearch />
            <NewNote />
          </>
        }
      />
    </div>
  )
}
export function LibraryList({ extra }: { extra?: ReactNode }) {
  const { data, isPending, error, refetch } = useLibrary()
  const { current, go, act, drop, select } = useFiles()
  const [sort, order] = useState('name'),
    [drag, setDrag] = useState(false)
  if (isPending) return <Loading />
  if (error) return <Problem error={error} retry={refetch} />
  const folders = data.folders.filter((f) => f.parent_id === current),
    docs = data.documents.filter((d) => d.folder_id === current)
  const path = trail(data.folders, current)
  const entries = [...folders, ...docs].sort((a, b) => {
    if ('name' in a !== 'name' in b) return 'name' in a ? -1 : 1
    if (sort === 'date') return Date.parse(b.created_at) - Date.parse(a.created_at)
    return entryName(a).localeCompare(entryName(b), 'zh-CN', { numeric: true })
  })
  return (
    <section
      className={'library-body scroll flex-fill' + (drag ? ' drag-over' : '')}
      onDragOver={(e) => {
        e.preventDefault()
        setDrag(true)
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node)) setDrag(false)
      }}
      onDrop={(e) => {
        setDrag(false)
        drop(e, current)
      }}
      onDragEnd={() => setDrag(false)}
    >
      <div className="breadcrumbs">
        <button onClick={() => go(null)}>全部资料</button>
        {path.map((f) => (
          <span key={f.id}>
            <ChevronRight size={14} />
            <button onClick={() => go(f.id)}>{f.name}</button>
          </span>
        ))}
      </div>
      <div className="library-content">
        <div className="page-head">
          <div>
            <h1>{path.at(-1)?.name || '我的资料'}</h1>
            <p>
              {folders.length} 个文件夹 · {docs.length} 份资料
            </p>
          </div>
          <div className="row wrap">
            {extra}
            <Button variant="outline" onClick={() => act({ kind: 'create', folder: current })}>
              <FolderPlus />
              新建文件夹
            </Button>
            <UploadButton folder={current} />
          </div>
        </div>
        {entries.length ? (
          <>
            <div className="file-row file-labels">
              <select aria-label="文件排序" value={sort} onChange={(e) => order(e.target.value)}>
                <option value="name">名称</option>
                <option value="date">最近添加</option>
              </select>
              <span>添加时间</span>
              <span>文件大小</span>
              <span>处理状态</span>
              <span>AI 检索</span>
            </div>
            {entries.map((e) => (
              <FileRow entry={e} key={('name' in e ? 'f' : 'd') + e.id} />
            ))}
          </>
        ) : (
          <div className="drop-empty">
            <Empty
              icon={Files}
              title="把你的学习资料放在这里"
              hint="拖入 PDF、DOCX、Markdown 文件或整个文件夹，目录结构会自动保留。"
            >
              <Button variant="outline" onClick={() => select(true, current)}>
                <FolderUp />
                选择文件夹
              </Button>
            </Empty>
          </div>
        )}
      </div>
    </section>
  )
}
function FileRow({ entry: e }: { entry: Entry }) {
  const { go, open, drop } = useFiles()
  const dir = 'name' in e
  return (
    <div
      className="file-row"
      {...dragProps(e)}
      onDrop={(event) => {
        if (dir) drop(event, e.id)
      }}
    >
      <button className="row" title={entryName(e)} onClick={() => (dir ? go(e.id) : open(e))}>
        <FileIcon entry={e} />
        <span className="truncate">{entryName(e)}</span>
      </button>
      <small>{dateTime(e.created_at)}</small>
      <small>{dir ? '—' : sizeLabel(e.file_size)}</small>
      {dir ? (
        <>
          <span />
          <span />
        </>
      ) : (
        <FileState doc={e} />
      )}
      <EntryMenu entry={e} />
    </div>
  )
}
function FileState({ doc }: { doc: Doc }) {
  return (
    <>
      <span className="file-state" title={doc.error_msg || undefined}>
        <i className={'status-dot ' + (doc.is_indexed ? doc.parse_status : '')} />
        {doc.is_indexed ? statusText[doc.parse_status] : '仅阅读'}
        {doc.is_indexed && doc.parse_status === 'failed' && (
          <Button
            size="icon"
            variant="ghost"
            title="重试"
            onClick={() => changeIndex(doc, true).catch(showError)}
          >
            <RefreshCw />
          </Button>
        )}
      </span>
      <button
        role="switch"
        aria-checked={doc.is_indexed}
        aria-label={'AI 检索 ' + doc.file_name}
        className="switch"
        onClick={() => changeIndex(doc).catch(showError)}
      />
    </>
  )
}
