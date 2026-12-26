import { afterEach, describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { streamAnswer } from '@/api/chat'
import { api, clearAccount, queries } from '@/api/client'
import { type Doc, type Library, scopeFields, scopeUnavailable } from '@/api/library'
import { checkSources, initialSources, noSources } from '@/api/sources'
import { useChat } from '@/stores/chat'
import { printableNote } from '@/components/ui/markdownContent'
import { registerEditor, unsavedWork } from '@/components/note-editor/draft'

const source: Doc = {
  id: 2,
  file_type: 'md',
  file_name: '讲义.md',
  created_at: '',
  updated_at: '',
  folder_id: 2,
  file_size: 100,
  is_indexed: true,
  parse_status: 'ready',
  note_id: 5,
  page_count: null,
  error_msg: null,
}
const library: Library = {
  folders: [{ id: 2, name: '教材', created_at: '', sort_order: 0, parent_id: null }],
  documents: [source, { ...source, id: 3, is_indexed: false }],
}

afterEach(() => {
  vi.unstubAllGlobals()
  queries.clear()
})

describe('资料选择', () => {
  it('区分目录和文档的同名编号，删除或移出索引后必须重新选择', () => {
    expect(scopeFields('d2')).toEqual({ document_id: 2, folder_id: null })
    expect(scopeFields('f2')).toEqual({ document_id: null, folder_id: 2 })
    expect(scopeUnavailable(library, 'd2')).toBe(false)
    expect(scopeUnavailable(library, 'f2')).toBe(false)
    for (const scope of ['d3', 'f3', 'd0', 'd', 'unknown'])
      expect(scopeUnavailable(library, scope)).toBe(true)
    expect(scopeUnavailable(undefined, 'f2')).toBe(true)
    expect(scopeUnavailable(undefined, '')).toBe(false)
  })
  it('当前资料不参与索引时，复习不能自行扩展到整个目录', () => {
    expect(initialSources(source, 2).document_ids).toEqual([2])
    expect(initialSources({ ...source, is_indexed: false }, 2).folder_ids).toEqual([])
    expect(initialSources({ ...source, parse_status: 'indexing' }, 2).folder_ids).toEqual([])
    expect(initialSources(undefined, 2).folder_ids).toEqual([2])
  })
  it('所选目录包含子目录，就绪前和删除后的项目需显式移除', () => {
    const tree = {
      folders: [...library.folders, { ...library.folders[0], id: 5, parent_id: 2 }],
      documents: [
        { ...source, folder_id: 5 },
        { ...source, id: 4, parse_status: 'indexing' as const },
      ],
    }
    const original = { ...noSources, folder_ids: [2, 7], document_ids: [4, 9] }
    const check = checkSources(tree, original)
    expect(check.included.has(2)).toBe(true)
    expect(check.unavailable).toBe(3)
    expect(check.retained).toEqual({ ...noSources, folder_ids: [2] })
    expect(check.empty).toBe(false)
    expect(original.document_ids).toEqual([4, 9])
    expect(scopeUnavailable(tree, 'd4')).toBe(true)
    expect(checkSources({ ...tree, documents: [] }, check.retained).empty).toBe(true)
    expect(checkSources({ ...tree, documents: [] }, { ...noSources, all_library: true }).empty).toBe(
      true,
    )
  })
  it('重新打开历史对话时区分已删除的范围与明确选择的全库', () => {
    const chat = {
      id: 3,
      title: '课程',
      updated_at: '',
      default_mode: 'general' as const,
      scope_folder_id: null,
      scope_document_id: null,
    }
    useChat.getState().select({ ...chat, scope_lost: true })
    useChat.getState().setMode('rag')
    expect(scopeUnavailable(library, useChat.getState().scope)).toBe(true)
    useChat.getState().select({ ...chat, scope_lost: false })
    expect(useChat.getState().scope).toBe('')
    useChat.getState().reset()
  })
})

describe('导出笔记', () => {
  it('正文首个同名一级标题去重，保留不同标题、二级标题和章节', () => {
    const rendered = (md: string) => renderToStaticMarkup(printableNote('目录', md))
    const html = rendered('\r\n# 目录  \r\n\r\n## 目录\r\n\r\n# 第一章')
    expect(html.match(/<h1>目录<\/h1>/g)).toHaveLength(1)
    expect(html).toContain('<h2>目录</h2>')
    expect(html).toContain('<h1>第一章</h1>')
    expect(rendered('# 目录和前言')).toContain('<h1>目录和前言</h1>')
  })
  it('保留公式，禁止加载外部图片或执行原始 HTML', () => {
    const html = renderToStaticMarkup(
      printableNote('数学', '$a+b$\n\n![图](https://example.org/remote.png)\n\n<script>noop()</script>'),
    )
    expect(html).toContain('katex')
    expect(html).not.toMatch(/<img|<script|remote\.png/)
  })
})

function answer(frames: string, events: unknown[] = []) {
  const bytes = new TextEncoder().encode(frames)
  vi.stubGlobal(
    'fetch',
    async () =>
      new Response(
        new ReadableStream({
          start(out) {
            for (const byte of bytes) out.enqueue(Uint8Array.of(byte))
            out.close()
          },
        }),
      ),
  )
  return streamAnswer(5, {}, new AbortController().signal, (kind, value) => events.push([kind, value]))
}

describe('流式消息', () => {
  it('跨数据包的中文、换行和结束标志只拼接一次', async () => {
    const events: unknown[] = []
    await answer(
      ': keep-alive\n\nevent: delta\r\ndata: "傅里叶"\r\n\r\nevent: done\ndata: {"id":5}\n\n',
      events,
    )
    expect(events).toEqual([
      ['delta', '傅里叶'],
      ['done', { id: 5 }],
    ])
  })
  it('只有部分正文、没有结束标志时提示中断', async () => {
    await expect(answer('event: delta\ndata: "开头"\n\n')).rejects.toThrow('回答中断')
  })
  it('服务返回错误后立即中止并展示原始提示', async () => {
    await expect(
      answer('event: error\ndata: "资料未就绪"\n\nevent: done\ndata: {}\n\n'),
    ).rejects.toThrow('资料未就绪')
  })
})

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((done) => {
    resolve = done
  })
  return { promise, resolve }
}

describe('退出与账号隔离', () => {
  it('退出等待刚离开页面的保存操作，再按当前用户提示未交答卷', async () => {
    vi.stubGlobal('sessionStorage', { 'zhi-note:21:1': 'other', 'zhi-answer:2/19': 'answer' })
    const pending = deferred<boolean>()
    const unmount = registerEditor(() => pending.promise)
    unmount()
    const check = unsavedWork(2)
    pending.resolve(false)
    expect(await check).toBe('未保存的笔记和未提交的答题草稿')
    expect(await unsavedWork(2)).toBe('未提交的答题草稿')
    expect(await unsavedWork(1)).toBe('')
  })
  it('退出后作废延迟抵达的写入结果，新账号仍可正常请求', async () => {
    const pending = deferred<void>()
    const request = () =>
      api.post(
        '/reviews',
        {},
        {
          adapter: async (config) => {
            await pending.promise
            return { config, data: 'ok', headers: {}, status: 201, statusText: 'Created' }
          },
        },
      )
    const previous = request()
    clearAccount()
    pending.resolve()
    await expect(previous).rejects.toMatchObject({ code: 'ERR_CANCELED' })
    expect((await request()).data).toBe('ok')
  })
})
