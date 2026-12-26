import { useEffect, useState, type ReactNode } from 'react'
import { ChevronRight, FolderPlus, LibraryBig, Search } from 'lucide-react'
import { type Entry, type FolderID, entryName, trail, useLibrary } from '@/api/library'
import { Loading, Problem } from '@/components/ui/common'
import { Button } from '@/components/ui/button'
import { dragProps, useFiles } from './LibraryProvider'
import { EntryMenu, FileIcon, UploadButton } from './EntryMenu'
export function Tree({
  active,
  onGo,
  extra,
}: {
  active?: number | null
  onGo?: () => void
  extra?: ReactNode
}) {
  const { data, isPending, error, refetch } = useLibrary()
  const [query, search] = useState(''),
    [expanded, set] = useState<Set<number>>(new Set())
  const { go, current, open, act, drop } = useFiles()
  useEffect(() => {
    if (current && data)
      set((prev) => new Set([...prev, ...trail(data.folders, current).map((f) => f.id)]))
  }, [current, data])
  const keyword = query.trim().toLowerCase()
  const byParent = new Map<FolderID, Entry[]>()
  for (const e of [...(data?.folders || []), ...(data?.documents || [])]) {
    if (keyword && !entryName(e).toLowerCase().includes(keyword)) continue
    const id = keyword ? null : 'name' in e ? e.parent_id : e.folder_id
    const items = byParent.get(id) ?? []
    items.push(e)
    byParent.set(id, items)
  }
  function render(id: FolderID, depth: number): ReactNode {
    return byParent.get(id)?.map((e) => {
      const isFolder = 'name' in e,
        isOpen = expanded.has(e.id),
        name = entryName(e)
      return (
        <div key={(isFolder ? 'f' : 'd') + e.id}>
          <div
            className={'tree-row' + ((isFolder ? current === e.id : active === e.id) ? ' selected' : '')}
            style={{ paddingLeft: Math.min(depth * 14, 100) + 4 }}
            {...dragProps(e)}
            onDragOver={(event) => event.preventDefault()}
            onDrop={(event) => drop(event, isFolder ? e.id : e.folder_id)}
          >
            {isFolder && !keyword ? (
              <button
                aria-label={(isOpen ? '折叠' : '展开') + name}
                className="caret"
                aria-expanded={isOpen}
                onClick={() => {
                  const next = new Set(expanded)
                  if (isOpen) next.delete(e.id)
                  else next.add(e.id)
                  set(next)
                }}
              >
                <ChevronRight size={14} />
              </button>
            ) : (
              <i />
            )}
            <button
              className="tree-main"
              title={name}
              onClick={() => {
                if (isFolder) {
                  go(e.id)
                  search('')
                  set(new Set([...expanded, e.id]))
                } else {
                  open(e)
                  onGo?.()
                }
              }}
            >
              <FileIcon entry={e} />
              <span className="truncate">{name}</span>
              {!isFolder && e.is_indexed && (
                <span title={e.error_msg || undefined} className={'status-dot ' + e.parse_status} />
              )}
            </button>
            <EntryMenu entry={e} />
          </div>
          {isFolder && !keyword && isOpen && render(e.id, depth + 1)}
        </div>
      )
    })
  }
  return (
    <aside
      className="tree-pane"
      onDragOver={(e) => e.preventDefault()}
      onDrop={(event) => drop(event, current)}
    >
      <header className="row between">
        <strong>资料库</strong>
        <div className="row">
          {extra}
          <Button
            size="icon"
            variant="ghost"
            title="新建文件夹"
            onClick={() => act({ kind: 'create', folder: current })}
          >
            <FolderPlus />
          </Button>
          <UploadButton mini folder={current} />
        </div>
      </header>
      <label className="tree-search">
        <Search size={15} />
        <input
          placeholder="搜索文件和文件夹"
          type="search"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
      </label>
      <div className="scroll flex-fill">
        <button
          className={'tree-root' + (current === null ? ' selected' : '')}
          onClick={() => {
            go(null)
            search('')
          }}
          onDrop={(e) => drop(e, null)}
        >
          <LibraryBig size={17} />
          全部资料
        </button>
        {isPending ? (
          <Loading />
        ) : error ? (
          <Problem error={error} retry={refetch} />
        ) : byParent.size ? (
          render(null, 0)
        ) : (
          <p className="tree-hint">{keyword ? '没有找到相关文件' : '拖入文件或文件夹，开始整理资料'}</p>
        )}
      </div>
    </aside>
  )
}
