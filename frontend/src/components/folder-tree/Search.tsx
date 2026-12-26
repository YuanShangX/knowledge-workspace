import { useMemo, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { BookOpen, Search } from 'lucide-react'
import { toast } from 'sonner'
import { api } from '@/api/client'
import { folderPaths, isReady, useLibrary, scopeFields, scopeUnavailable } from '@/api/library'
import { Button } from '@/components/ui/button'
import { Modal, Problem } from '@/components/ui/common'
import { useFiles } from './LibraryProvider'
import { useWorkspace } from '@/stores/workspace'

export interface Citation {
  document_id: number
  file_name: string
  page_no: number | null
  snippet: string
  heading?: string
  chunk_id?: number
}
export function CitationCard({
  item,
  close,
  compact = false,
}: {
  item: Citation
  close?: () => void
  compact?: boolean
}) {
  const { open } = useFiles()
  const { data } = useLibrary()
  const doc = data?.documents.find((d) => d.id === item.document_id)
  return (
    <button
      className={'citation' + (compact ? ' short' : '')}
      onClick={() => {
        if (!doc) {
          toast.error('引用的资料已移除')
          return
        }
        open(doc, item.page_no ?? 1)
        if (window.innerWidth < 780) useWorkspace.getState().toggleChat(false)
        close?.()
      }}
    >
      <strong>
        <BookOpen size={15} />
        {doc?.file_name || item.file_name}
        {item.page_no ? ' · 第 ' + item.page_no + ' 页' : ''}
      </strong>
      {item.heading && <small>{item.heading}</small>}
      <p>{item.snippet}</p>
    </button>
  )
}
export function ScopeSelect({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const { data } = useLibrary()
  const paths = useMemo(() => folderPaths(data?.folders ?? []), [data?.folders])
  const path = (id: number | null) => (id ? (paths.get(id)?.map((f) => f.name) ?? []) : [])
  return (
    <select aria-label="检索范围" value={value} onChange={(e) => onChange(e.target.value)}>
      <option value="">全部资料</option>
      {scopeUnavailable(data, value) && (
        <option value={value} disabled>
          原范围不可用
        </option>
      )}
      <optgroup label="文件夹（含子目录）">
        {data?.folders.map((f) => (
          <option key={f.id} value={'f' + f.id}>
            {path(f.id).join(' / ')}
          </option>
        ))}
      </optgroup>
      <optgroup label="文档与笔记">
        {data?.documents.filter(isReady).map((d) => (
          <option key={d.id} value={'d' + d.id}>
            {[...path(d.folder_id), d.file_name].join(' / ')}
          </option>
        ))}
      </optgroup>
    </select>
  )
}
export function ContentSearch() {
  const { current } = useFiles()
  const { data } = useLibrary()
  const [open, toggle] = useState(false),
    [scope, set] = useState('')
  const unavailable = scopeUnavailable(data, scope)
  const search = useMutation({
    mutationFn: async (query: string) =>
      (await api.post<Citation[]>('/search', { query, ...scopeFields(scope) }, { timeout: 120000 }))
        .data,
  })
  return (
    <>
      <Button
        title="搜索正文"
        variant="outline"
        onClick={() => {
          search.reset()
          set(current ? 'f' + current : '')
          toggle(true)
        }}
      >
        <Search />
        搜索正文
      </Button>
      <Modal
        wide
        open={open}
        title="搜索正文"
        onClose={() => toggle(false)}
        description="在已就绪的资料和笔记中查找相关段落。"
      >
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault()
            if (!unavailable) search.mutate(String(new FormData(e.currentTarget).get('query')))
          }}
        >
          <ScopeSelect
            value={scope}
            onChange={(v) => {
              search.reset()
              set(v)
            }}
          />
          <div className="row">
            <input
              className="flex-fill"
              autoFocus
              name="query"
              placeholder="输入关键词或问题"
              required
              maxLength={2000}
            />
            <Button type="submit" busy={search.isPending} disabled={unavailable}>
              搜索
            </Button>
          </div>
        </form>
        {unavailable && <p role="alert">原检索范围已不可用，请重新选择资料。</p>}
        {!unavailable && search.isError && <Problem error={search.error} />}
        {!unavailable && search.data?.length === 0 && (
          <p>没有可检索的段落。请检查索引状态或切换范围。</p>
        )}
        {!unavailable &&
          search.data?.map((hit) => (
            <CitationCard key={hit.chunk_id} item={hit} close={() => toggle(false)} />
          ))}
      </Modal>
    </>
  )
}
