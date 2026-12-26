import { describe, expect, it } from 'vitest'
import { today } from './utils'
import { sizeLabel, trail, type Folder } from '@/api/library'

describe('文件信息', () => {
  it('显示从根目录到当前目录的路径', () => {
    const dirs: Folder[] = [
      { id: 2, name: '章节', parent_id: 1, created_at: '', sort_order: 0 },
      { id: 1, name: '教材', parent_id: null, created_at: '', sort_order: 0 },
    ]
    expect(trail(dirs, 2).map((f) => f.name)).toEqual(['教材', '章节'])
    expect(trail(dirs, 3)).toEqual([])
  })
  it('换算文件大小', () => {
    expect(sizeLabel(1024)).toBe('1.0 KB')
    expect(sizeLabel(1024 ** 2)).toBe('1.0 MB')
  })
  it('按本地日期生成日历值', () => {
    expect(today(new Date(2028, 0, 1, 0, 5))).toBe('2028-01-01')
  })
})
