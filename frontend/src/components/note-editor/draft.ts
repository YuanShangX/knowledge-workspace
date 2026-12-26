import type { Note } from '@/api/notes'

export interface Draft {
  version: string
  body: string
}
export function draftKey(uid: number, id: number) {
  return 'zhi-note:' + uid + ':' + id
}
export function loadDraft(key: string): Draft | null {
  try {
    const draft = JSON.parse(sessionStorage.getItem(key) || 'null')
    return typeof draft?.body === 'string' && typeof draft.version === 'string' ? draft : null
  } catch {
    return null
  }
}
export function backup(key: string, base: Note, body: string) {
  try {
    if (base.content_md === body) sessionStorage.removeItem(key)
    else sessionStorage.setItem(key, JSON.stringify({ version: base.updated_at, body }))
    return true
  } catch {
    return false
  }
}
export function clearSavedDraft(key: string, saved: Note) {
  if (loadDraft(key)?.body === saved.content_md) sessionStorage.removeItem(key)
}

// The editor can unmount while its last save is still in flight. Logout must
// wait for both the open editor and writes from pages the user just left.
type Save = () => Promise<boolean>
const editors = new Set<Save>()
const leaving = new Set<Promise<boolean>>()

export function registerEditor(save: Save) {
  editors.add(save)
  return () => {
    editors.delete(save)
    const pending = save().catch(() => false)
    leaving.add(pending)
    void pending.finally(() => leaving.delete(pending))
  }
}

export async function unsavedWork(uid: number) {
  const saved = await Promise.all([...leaving, ...Array.from(editors, (save) => save())])
  const keys = Object.keys(sessionStorage)
  const unsaved = []
  if (saved.includes(false) || keys.some((key) => key.startsWith('zhi-note:' + uid + ':')))
    unsaved.push('未保存的笔记')
  if (keys.some((key) => key.startsWith('zhi-answer:' + uid + '/'))) unsaved.push('未提交的答题草稿')
  return unsaved.join('和')
}
