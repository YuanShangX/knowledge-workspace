import { create } from 'zustand'
import type { Chat, Mode } from '@/api/chat'
interface CurrentChat {
  id: number | null
  mode: Mode
  scope: string
  select: (chat: Chat | null) => void
  setMode: (mode: Mode) => void
  setScope: (scope: string) => void
  reset: () => void
}
const initial = { id: null, mode: 'rag' as Mode, scope: '' }
export const useChat = create<CurrentChat>()((set) => ({
  ...initial,
  select: (chat) =>
    set(
      chat
        ? {
            id: chat.id,
            mode: chat.default_mode,
            scope: chat.scope_lost
              ? 'unavailable'
              : chat.scope_folder_id
                ? 'f' + chat.scope_folder_id
                : chat.scope_document_id
                  ? 'd' + chat.scope_document_id
                  : '',
          }
        : { id: null },
    ),
  setMode: (mode) => set({ mode }),
  setScope: (scope) => set({ scope }),
  reset: () => set(initial),
}))
