import { clearAccount, headers } from './client'
import type { Citation } from '@/components/folder-tree/Search'
export type Mode = 'rag' | 'general'
export interface Chat {
  id: number
  title: string
  default_mode: Mode
  scope_folder_id: number | null
  scope_document_id: number | null
  scope_lost: boolean
  updated_at: string
}
export interface ToolLink {
  kind: string
  id?: number
  date?: string
  remaining?: number[]
}
export interface Trace {
  name: string
  status: 'running' | 'done' | 'error'
  link?: ToolLink
}
export interface Message {
  id: number
  role: 'user' | 'assistant'
  mode: Mode
  content: string
  citations: Citation[]
  tool_calls: Trace[]
  image_url: string | null
}
export function parseEvent(input: string) {
  const lines = input.split(/\r?\n/)
  const kind = lines
    .find((l) => l.startsWith('event:'))
    ?.slice(6)
    .trim()
  const data = lines
    .filter((l) => l.startsWith('data:'))
    .map((l) => l.slice(5).trimStart())
    .join('\n')
  if (!kind || !data) return null
  return { kind, data: JSON.parse(data) }
}
export async function streamAnswer(
  id: number,
  payload: object,
  signal: AbortSignal,
  onEvent: (type: string, value: unknown) => void,
) {
  const response = await fetch('/api/chats/' + id + '/stream', {
    method: 'POST',
    headers: { ...headers, 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    signal,
  })
  if (!response.ok || !response.body) {
    if (response.status === 401) clearAccount()
    const err = await response.json().catch(() => ({}))
    throw Error(err.detail || '无法开始对话，请稍后重试')
  }
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = '',
    finished = false
  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += value
      const frames = buffer.split(/\r?\n\r?\n/)
      buffer = frames.pop() || ''
      for (const frame of frames) {
        const event = parseEvent(frame)
        if (!event) continue
        if (event.kind === 'error') throw Error(event.data)
        if (event.kind === 'done') finished = true
        onEvent(event.kind, event.data)
      }
    }
  } finally {
    reader.releaseLock()
  }
  if (!finished) throw Error('回答中断，请检查网络后重试')
}
