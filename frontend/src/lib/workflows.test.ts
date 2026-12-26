import { describe, it, expect } from 'vitest'
import { clockText, dateShift, duration, weekStart } from '@/api/planning'
import { parseEvent } from '@/api/chat'
import { draftKey } from '@/components/note-editor/draft'

describe('学习日历和计时', () => {
  it('跨年跨月和闰日保留日历日期', () => {
    expect(dateShift('2027-01-01', -1)).toBe('2026-12-31')
    expect(dateShift('2028-02-28', 1)).toBe('2028-02-29')
    expect(dateShift('2028-02-29', 1)).toBe('2028-03-01')
    expect(dateShift('2026-11-01', 1)).toBe('2026-11-02')
  })
  it('从周一开始，周日在本周内', () => {
    expect(weekStart('2027-01-03')).toBe('2026-12-28')
    expect(weekStart('2027-01-04')).toBe('2027-01-04')
  })
  it('专注时间格式与小时边界', () => {
    expect(clockText(0)).toBe('00:00')
    expect(clockText(59)).toBe('00:59')
    expect(clockText(1500)).toBe('25:00')
    expect(clockText(3000)).toBe('50:00')
    expect(duration(59)).toBe('59 秒')
    expect(duration(60)).toBe('1 分')
    expect(duration(3660)).toBe('1 小时 1 分')
  })
})
describe('对话与草稿', () => {
  it('SSE 支持两种换行和多行 JSON', () => {
    expect(parseEvent('event: delta\r\ndata: "知识点"')).toEqual({ kind: 'delta', data: '知识点' })
    expect(parseEvent('event: tools\ndata: [\ndata: {"name":"get_exam_info"}\ndata: ]')).toEqual({
      kind: 'tools',
      data: [{ name: 'get_exam_info' }],
    })
    expect(parseEvent(': heartbeat')).toBeNull()
  })
  it('错误流不能被识别为成功', () => {
    expect(() => parseEvent('event: done\ndata: {')).toThrow()
    expect(parseEvent('event: done')).toBeNull()
  })
  it('草稿键区分用户和笔记', () => {
    expect(new Set([draftKey(1, 2), draftKey(2, 1), draftKey(1, 22), draftKey(12, 2)]).size).toBe(4)
  })
})
