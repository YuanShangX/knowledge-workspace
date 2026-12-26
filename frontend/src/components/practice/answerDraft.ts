import type { Mark, Sheet } from '@/api/practice'

export interface AnswerDraft {
  answers: Record<number, string>
  // Only a draft actually submitted from this tab can be acknowledged by a newer attempt.
  submittingAfter?: number | null
}
export const emptyDraft: AnswerDraft = { answers: {} }

export function decodeDraft(text: string | null): AnswerDraft {
  if (!text) return emptyDraft
  try {
    const value = JSON.parse(text)
    // Older clients saved the answers object without submission metadata.
    const answers = value?.answers ?? value
    if (!answers || typeof answers !== 'object' || Array.isArray(answers)) return emptyDraft
    if (
      !Object.entries(answers).every(([id, body]) => /^[1-9]\d*$/.test(id) && typeof body === 'string')
    )
      return emptyDraft
    const after = value.submittingAfter
    return after === null || Number.isSafeInteger(after)
      ? { answers, submittingAfter: after }
      : { answers }
  } catch {
    return emptyDraft
  }
}

export function restoreDraft(key: string) {
  try {
    return decodeDraft(sessionStorage.getItem(key))
  } catch {
    return emptyDraft
  }
}

export function storeDraft(key: string, value: AnswerDraft) {
  try {
    if (value.submittingAfter === undefined && !Object.values(value.answers).some((v) => v.trim()))
      sessionStorage.removeItem(key)
    else sessionStorage.setItem(key, JSON.stringify(value))
    return true
  } catch {
    return false
  }
}

export function matchesAttempt(draft: AnswerDraft, id: number, result?: Mark | null) {
  return (
    !!result &&
    draft.submittingAfter !== undefined &&
    draft.submittingAfter !== result.id &&
    result.answer === draft.answers[id]?.trim()
  )
}

export function clearSubmittedDraft(key: string, submitted: AnswerDraft) {
  // A response may arrive after the view has unmounted and another edit has begun.
  const current = restoreDraft(key)
  if (
    current.submittingAfter === undefined ||
    current.submittingAfter !== submitted.submittingAfter ||
    Object.keys(current.answers).length !== Object.keys(submitted.answers).length ||
    Object.entries(current.answers).some(([id, text]) => submitted.answers[Number(id)] !== text)
  )
    return false
  return storeDraft(key, emptyDraft)
}

export function differentAnswers(draft: AnswerDraft, sheet: Sheet | null) {
  if (sheet?.status !== 'completed') return []
  return sheet.items.flatMap((item, index) => {
    const answer = draft.answers[item.id]
    return answer?.trim() && answer.trim() !== item.result?.answer ? [{ number: index + 1, answer }] : []
  })
}
