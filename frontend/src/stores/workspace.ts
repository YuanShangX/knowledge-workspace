import { create } from 'zustand'
export type BBox = [number, number, number, number]
export interface ReadingContext {
  document_id: number
  page_no: number | null
  name: string
  text?: string
  image?: string
}
interface State {
  pane: 'note' | 'reading'
  selectPane: (pane: State['pane']) => void
  documentId: number | null
  page: number
  noteId: number | null
  context: ReadingContext | null
  chatOpen: boolean
  openDocument: (id: number, page?: number) => void
  setPage: (page: number) => void
  closeDocument: () => void
  edit: (id: number | null) => void
  ask: (value: ReadingContext | null) => void
  toggleChat: (value: boolean) => void
  reset: () => void
}
const initial = {
  pane: 'reading' as const,
  documentId: null,
  page: 1,
  noteId: null,
  context: null,
  chatOpen: false,
}
export const useWorkspace = create<State>()((set) => ({
  ...initial,
  selectPane: (pane) => set({ pane }),
  openDocument: (id, page = 1) => set({ documentId: id, page, pane: 'reading' }),
  setPage: (page) => set({ page }),
  closeDocument: () => set({ documentId: null, page: 1, pane: 'note' }),
  edit: (noteId) => set({ noteId, pane: noteId ? 'note' : 'reading' }),
  ask: (context) => set({ context, chatOpen: true }),
  toggleChat: (chatOpen) => set({ chatOpen }),
  reset: () => set(initial),
}))
