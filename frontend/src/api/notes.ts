import { isAxiosError } from 'axios'
import { useQuery } from '@tanstack/react-query'
import { api, get, queries } from './client'
import { refreshLibrary, type FolderID } from './library'
import { useWorkspace, type BBox } from '@/stores/workspace'
export interface Note {
  id: number
  title: string
  folder_id: FolderID
  document_id: number
  updated_at: string
  note_type: string
  content_md: string
}
export interface Highlight {
  id: number
  document_id: number
  page_no: number
  selected_text: string
  rects: BBox[]
  color: 'yellow' | 'mint' | 'pink'
  comment: string | null
}
export function noteKey(id: number) {
  return ['note', id]
}
export function useNotes() {
  return useQuery({
    queryKey: ['notes'],
    queryFn: () => get<Omit<Note, 'content_md'>[]>('/notes'),
    staleTime: 0,
    refetchOnWindowFocus: 'always',
  })
}
const writes = new Map<number, Promise<Note>>()
export async function fetchNote(id: number) {
  // A just-unmounted editor may still be committing its last keystrokes.
  const pending = writes.get(id)
  if (pending) await pending.catch(() => undefined)
  return get<Note>('/notes/' + id)
}
export function openNote(note: Note) {
  queries.setQueryData(noteKey(note.id), note)
  useWorkspace.getState().edit(note.id)
  void refreshLibrary()
}
export async function createNote(title: string, folder_id: FolderID, content_md = '') {
  const note = (await api.post<Note>('/notes', { title, folder_id, content_md })).data
  openNote(note)
  return note
}
export async function saveNote(note: Note, content_md: string) {
  const pending = persistNote(note, content_md)
  writes.set(note.id, pending)
  try {
    return await pending
  } finally {
    if (writes.get(note.id) === pending) writes.delete(note.id)
  }
}
async function persistNote(note: Note, content_md: string) {
  const url = '/notes/' + note.id
  const write = async (version: string) =>
    (await api.put<Note>(url, { content_md, expected_updated_at: version })).data
  let updated: Note
  try {
    updated = await write(note.updated_at)
  } catch (error) {
    if (!isAxiosError(error) || error.response?.status !== 409) throw error
    // Moving or renaming a document also advances the note's timestamp.
    // Only retry against a freshly read version whose body is unchanged.
    const remote = await get<Note>(url)
    if (remote.content_md === content_md) updated = remote
    else if (remote.content_md === note.content_md && remote.document_id === note.document_id)
      updated = await write(remote.updated_at)
    else throw error
  }
  queries.setQueryData(noteKey(note.id), updated)
  void refreshLibrary()
  return updated
}
export function refreshNoteMetadata() {
  void queries.invalidateQueries({ queryKey: ['note'] })
  void queries.invalidateQueries({ queryKey: ['notes'] })
}
export async function appendMarkdown(
  text: string,
  folder: FolderID,
  forceNew = false,
  title = '学习笔记',
) {
  const id = useWorkspace.getState().noteId
  if (!id || forceNew) return createNote(title, folder, text)
  const event = new CustomEvent('zhi-insert', { cancelable: true, detail: { id, text } })
  if (!window.dispatchEvent(event)) return
  const note = await fetchNote(id)
  await saveNote(note, note.content_md + '\n\n' + text)
}
