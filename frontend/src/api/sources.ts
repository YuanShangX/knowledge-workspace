import { useMemo, useState } from 'react'
import { type Doc, type Library, isReady, useLibrary, folderPaths } from './library'

export interface Sources {
  all_library: boolean
  folder_ids: number[]
  document_ids: number[]
}
export const noSources: Sources = { all_library: false, folder_ids: [], document_ids: [] }
export function initialSources(doc: Doc | undefined, folder: number | null): Sources {
  if (doc) return isReady(doc) ? { ...noSources, document_ids: [doc.id] } : noSources
  return folder ? { ...noSources, folder_ids: [folder] } : noSources
}

// Never silently drop an explicitly selected source or widen it to the whole library.
export function checkSources(data: Library, value: Sources) {
  const paths = folderPaths(data.folders)
  const folders = new Set(value.folder_ids)
  const included = new Set<number>()
  const ready = new Set<number>()
  for (const doc of data.documents) {
    if (!isReady(doc)) continue
    ready.add(doc.id)
    if (doc.folder_id && paths.get(doc.folder_id)?.some((f) => folders.has(f.id))) included.add(doc.id)
  }
  const retained = {
    all_library: value.all_library,
    folder_ids: value.folder_ids.filter((id) => paths.has(id)),
    document_ids: value.document_ids.filter((id) => ready.has(id)),
  }
  const unavailable =
    value.folder_ids.length +
    value.document_ids.length -
    retained.folder_ids.length -
    retained.document_ids.length
  const empty = value.all_library ? !ready.size : !retained.document_ids.length && !included.size
  return { retained, unavailable, empty, included, paths }
}

export function useSourceSelection(initial: Sources = noSources) {
  const [value, change] = useState(initial)
  const library = useLibrary()
  const { data } = library
  const check = useMemo(() => data && checkSources(data, value), [data, value])
  const selected = value.all_library || value.document_ids.length > 0 || value.folder_ids.length > 0
  const blocked = selected && (!check || !!check.unavailable || check.empty || library.isError)
  return { value, change, library, check, selected, blocked }
}
