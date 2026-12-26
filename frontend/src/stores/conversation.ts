import { create } from 'zustand'
import { toast } from 'sonner'
import { api, queries } from '@/api/client'
import { type Chat, type Message, type Trace, streamAnswer } from '@/api/chat'
import { type Library, scopeFields, scopeUnavailable } from '@/api/library'
import { useWorkspace } from '@/stores/workspace'
import { useChat } from '@/stores/chat'

interface Conversation {
  text: string
  error: unknown
  reply: Message | null
  pending: Message | null
  completed: Trace[]
  status: string
  input: (text: string) => void
  reset: () => void
}
const initial = { text: '', error: null, reply: null, pending: null, status: '', completed: [] }
let active: AbortController | null = null
export function stopAnswer() {
  active?.abort()
}

// Keep a running turn alive while the user opens another panel or page. The
// account provider explicitly stops it on session changes.
export const useConversation = create<Conversation>()((set) => ({
  ...initial,
  input: (text) => set({ text }),
  reset: () => {
    stopAnswer()
    active = null
    set(initial)
  },
}))

function refreshAfterTurn() {
  void queries.invalidateQueries({ queryKey: ['chats'] })
  // A tool may already have committed even when the response was interrupted.
  void queries.invalidateQueries({
    predicate: (q) =>
      [
        'library',
        'tasks',
        'knowledge',
        'focus',
        'practice',
        'grading',
        'plans',
        'note',
        'notes',
        'insights',
      ].includes(String(q.queryKey[0])),
  })
}

export async function sendQuestion() {
  const text = useConversation.getState().text.trim()
  if (!text || active) return
  const { id, mode, scope } = useChat.getState()
  const { context, documentId, noteId, page } = useWorkspace.getState()
  const change = useConversation.setState
  const library = queries.getQueryData<Library>(['library'])
  const readingId =
    documentId ?? (noteId ? library?.documents.find((d) => d.note_id === noteId)?.id : null)
  if (mode === 'rag' && scopeUnavailable(library, scope)) return
  const abort = new AbortController()
  active = abort
  let key = id
  const pending: Message = {
    id: -1,
    mode,
    role: 'user',
    content: text,
    citations: [],
    tool_calls: [],
    image_url: context?.image || null,
  }
  let reply: Message = { ...pending, role: 'assistant', content: '', image_url: null }
  change({ text: '', pending, reply, error: null, status: '正在连接', completed: [] })
  try {
    if (!key) {
      const chat = (
        await api.post<Chat>('/chats', { title: text.slice(0, 40) }, { signal: abort.signal })
      ).data
      if (active !== abort) return
      key = chat.id
      useChat.setState({ id: key })
      void queries.invalidateQueries({ queryKey: ['chats'] })
    }
    // A server still on the previous schema does not accept the explicit reset flag.
    const saved = queries.getQueryData<Chat[]>(['chats'])?.find((chat) => chat.id === key)
    const selectAll = mode === 'rag' && !scope && saved && 'scope_lost' in saved
    const req = {
      question: text,
      mode,
      ...scopeFields(mode === 'rag' ? scope : ''),
      ...(selectAll ? { all_library: true } : {}),
      selection: context?.text,
      image: context?.image,
      reading_id: context?.document_id ?? (mode === 'rag' ? readingId : null),
      page_no: context?.page_no ?? (documentId && mode === 'rag' ? page : null),
    }
    await streamAnswer(key, req, abort.signal, (kind, data) => {
      if (active !== abort) return
      if (kind === 'status') return change({ status: String(data) })
      if (kind === 'delta') reply = { ...reply, content: reply.content + data }
      if (kind === 'citations') reply = { ...reply, citations: data as Message['citations'] }
      if (kind === 'tools') reply = { ...reply, tool_calls: data as Message['tool_calls'] }
      change(kind === 'delta' ? { reply, status: '' } : { reply })
    })
    if (active !== abort) return
    if (useWorkspace.getState().context === context) useWorkspace.setState({ context: null })
    const visible = useWorkspace.getState().chatOpen && location.pathname === '/workspace'
    if (!visible) toast.success('伴学回答已保存，可回工作台查看')
    await queries.invalidateQueries({ queryKey: ['messages', key] })
  } catch (error) {
    if (active !== abort) return
    if (key) void queries.invalidateQueries({ queryKey: ['messages', key] })
    // Never replay an agent turn. It may already have committed a task, note or paper.
    const completed = reply.tool_calls.filter((item) => item.status === 'done' && item.link)
    change({ text, completed, error: abort.signal.aborted ? null : error })
    if (abort.signal.aborted) toast.info('已停止回答，已完成的操作会保留')
    else if (location.pathname !== '/workspace' || !useWorkspace.getState().chatOpen)
      toast.error('伴学回答未完成，请回工作台查看')
  } finally {
    if (active === abort) {
      if (key) refreshAfterTurn()
      active = null
      change({ pending: null, reply: null, status: '' })
    }
  }
}
