import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  clearSubmittedDraft,
  decodeDraft,
  emptyDraft,
  differentAnswers,
  matchesAttempt,
  restoreDraft,
  storeDraft,
  type AnswerDraft,
} from '@/components/practice/answerDraft'
import type { Mark, Sheet } from '@/api/practice'

const mark = { id: 31, answer: 'B' } as Mark

describe('交卷后的草稿核对', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })
  it('离开页面后收到成绩只清理对应的提交，保留同题的新稿与新一轮重练', () => {
    const items = new Map<string, string>()
    vi.stubGlobal('sessionStorage', {
      getItem: (key: string) => items.get(key) ?? null,
      setItem: (key: string, value: string) => items.set(key, value),
      removeItem: (key: string) => items.delete(key),
    })
    const submitted = { answers: { 7: 'A' }, submittingAfter: null }
    const drafts: AnswerDraft[] = [
      { ...submitted, submittingAfter: 77 },
      { answers: { 7: 'A' } },
      { ...submitted, answers: { 7: 'B' } },
      { ...submitted, answers: { 7: 'A', 8: '其他' } },
    ]
    for (const current of drafts) {
      storeDraft('draft', current)
      expect(clearSubmittedDraft('draft', submitted)).toBe(false)
      expect(restoreDraft('draft')).toEqual(current)
    }
    storeDraft('draft', submitted)
    expect(clearSubmittedDraft('draft', submitted)).toBe(true)
    expect(items.size).toBe(0)
  })
  it('只接收答案结构，兼容原有无元数据的草稿', () => {
    for (const input of [null, 'malformed', 'null', '{"1":12}', '[]', '{"answers":{"1":false}}'])
      expect(decodeDraft(input)).toEqual(emptyDraft)
    expect(decodeDraft('{"1":"A"}')).toEqual({ answers: { 1: 'A' } })
    const submitted = { answers: { 1: 'B' }, submittingAfter: null }
    expect(decodeDraft(JSON.stringify(submitted))).toEqual(submitted)
  })
  it('只有本页曾提交、作答匹配且产生了新成绩时才清除单题草稿', () => {
    const draft = { answers: { 1: ' B ' } }
    expect(matchesAttempt(draft, 1, mark)).toBe(false)
    expect(matchesAttempt({ ...draft, submittingAfter: 31 }, 1, mark)).toBe(false)
    expect(matchesAttempt({ ...draft, submittingAfter: 11 }, 1, mark)).toBe(true)
    expect(matchesAttempt({ ...draft, submittingAfter: null }, 1, mark)).toBe(true)
    expect(matchesAttempt({ ...draft, submittingAfter: null }, 1, { ...mark, answer: 'C' })).toBe(false)
  })
  it('按试卷顺序标注另一窗口已提交的不同答案，忽略空白与相同答案', () => {
    const draft = { answers: { 9: ' A ', 18: ' B ', 20: '', 42: '推导' } }
    const sheet = {
      status: 'completed',
      items: [9, 18, 20, 42].map((id) => ({ id, result: mark })),
    } as Sheet
    expect(differentAnswers(draft, null)).toEqual([])
    expect(differentAnswers(draft, { ...sheet, status: 'draft' })).toEqual([])
    expect(differentAnswers(draft, sheet)).toEqual([
      { number: 1, answer: ' A ' },
      { number: 4, answer: '推导' },
    ])
  })
})
