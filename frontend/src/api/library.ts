import { useQuery } from '@tanstack/react-query'
import { api, get, queries } from './client'
export type FolderID = number | null
export interface Folder {
  id: number
  name: string
  parent_id: FolderID
  created_at: string
  sort_order: number
}
export interface Doc {
  id: number
  file_name: string
  file_type: 'pdf' | 'md' | 'docx'
  file_size: number
  folder_id: FolderID
  page_count: number | null
  is_indexed: boolean
  parse_status: 'uploaded' | 'parsing' | 'indexing' | 'ready' | 'failed'
  error_msg: string | null
  note_id: number | null
  updated_at: string
  created_at: string
}
export type Entry = Folder | Doc
export interface Library {
  documents: Doc[]
  folders: Folder[]
}
export function useLibrary() {
  return useQuery({
    queryKey: ['library'],
    queryFn: () => get<Library>('/library'),
    refetchOnWindowFocus: 'always',
    refetchInterval: (q) =>
      q.state.data?.documents.some(
        (d) =>
          d.is_indexed &&
          d.file_size > 0 &&
          ['uploaded', 'parsing', 'indexing'].includes(d.parse_status),
      )
        ? 3500
        : false,
  })
}
// Other tabs fetch their own authorized data. Do not broadcast titles or contents.
const changes = new BroadcastChannel('zhi-library')
changes.onmessage = () => {
  void queries.invalidateQueries({ queryKey: ['library'] })
  void queries.invalidateQueries({ queryKey: ['notes'] })
}
export function refreshLibrary() {
  changes.postMessage('refresh')
  return queries.invalidateQueries({ queryKey: ['library'] })
}
export const entryName = (e: Entry) => ('name' in e ? e.name : e.file_name)
export const parent = (e: Entry) => ('name' in e ? e.parent_id : e.folder_id)
export const entryURL = (e: Entry) => ('name' in e ? '/folders/' : '/documents/') + e.id
export const downloadURL = (doc: Doc) => '/api/documents/' + doc.id + '/file'
export const isReady = (doc: Doc) => doc.is_indexed && doc.parse_status === 'ready'
export const statusText = {
  uploaded: '已上传',
  parsing: '解析中',
  indexing: '向量化索引中',
  ready: '已就绪',
  failed: '解析失败',
}
export function trail(folders: Folder[], id: FolderID) {
  const byId = new Map(folders.map((f) => [f.id, f]))
  return tracePath(byId, id)
}
export function folderPaths(folders: Folder[]) {
  const byId = new Map(folders.map((f) => [f.id, f]))
  return new Map(folders.map((f) => [f.id, tracePath(byId, f.id)]))
}
function tracePath(byId: Map<number, Folder>, id: FolderID) {
  const path: Folder[] = []
  let cur = id ? byId.get(id) : null
  while (cur && path.length < byId.size) {
    path.unshift(cur)
    cur = cur.parent_id ? byId.get(cur.parent_id) : null
  }
  return path
}
export async function changeIndex(doc: Doc, retry = false) {
  await api.patch(
    entryURL(doc),
    retry ? { retry: true, is_indexed: true } : { is_indexed: !doc.is_indexed },
  )
  await refreshLibrary()
}
export function sizeLabel(n: number) {
  return n < 1024
    ? n + ' B'
    : n < 1048576
      ? (n / 1024).toFixed(1) + ' KB'
      : (n / 1048576).toFixed(1) + ' MB'
}

export function scopeFields(scope: string) {
  return {
    folder_id: scope.startsWith('f') ? Number(scope.slice(1)) : null,
    document_id: scope.startsWith('d') ? Number(scope.slice(1)) : null,
  }
}
export function scopeUnavailable(library: Library | undefined, scope: string) {
  if (!scope) return false
  if (!library) return true
  const { folder_id, document_id } = scopeFields(scope)
  return folder_id
    ? !library.folders.some((f) => f.id === folder_id)
    : !library.documents.some((d) => d.id === document_id && isReady(d))
}
