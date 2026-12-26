import { useEffect, useState, useRef } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  ChevronLeft,
  ChevronRight,
  Crop,
  Highlighter,
  ListTree,
  Minus,
  Plus,
  Search,
  Trash2,
} from 'lucide-react'
import type { PDFDocumentProxy } from 'pdfjs-dist'
import { get, api, showError } from '@/api/client'
import type { Doc } from '@/api/library'
import type { Highlight } from '@/api/notes'
import { useWorkspace } from '@/stores/workspace'
import { Button } from '@/components/ui/button'
import { Loading, Problem } from '@/components/ui/common'
import { loadPdf, outline } from './pdf'
import { PdfPage } from './PdfPage'

export default function PdfViewer({ doc }: { doc: Doc }) {
  const [pdf, set] = useState<PDFDocumentProxy>(),
    [error, fail] = useState<unknown>()
  useEffect(() => {
    let live = true
    const task = loadPdf(doc.id)
    task.promise
      .then((file) => {
        if (live) set(file)
      })
      .catch(() => {
        if (live)
          fail(
            new Error(
              doc.file_type === 'docx'
                ? '转换未成功，请切换到 Word 原文'
                : '无法读取 PDF，请检查文件或重新登录',
            ),
          )
      })
    return () => {
      live = false
      void task.destroy().catch(() => {})
    }
  }, [doc.id, doc.file_type])
  if (error) return <Problem error={error} />
  if (!pdf)
    return (
      <Loading
        label={doc.file_type === 'docx' ? '正在生成分页预览，首次打开需要一些时间' : '正在打开 PDF'}
      />
    )
  return <Pages pdf={pdf} doc={doc} />
}
function Pages({ pdf, doc }: { pdf: PDFDocumentProxy; doc: Doc }) {
  const { page, setPage } = useWorkspace()
  const [zoom, scale] = useState(1),
    [crop, enable] = useState(false),
    [width, resize] = useState(0),
    [menu, toggle] = useState(''),
    [find, search] = useState(''),
    [count, setCount] = useState(0),
    [match, setMatch] = useState(0)
  const region = useRef<HTMLDivElement>(null)
  const directory = useQuery({ queryKey: ['outline', doc.id], queryFn: () => outline(pdf) })
  const url = '/documents/' + doc.id + '/highlights'
  const marks = useQuery({ queryKey: [url], queryFn: () => get<Highlight[]>(url) })
  function jump(n: number) {
    setPage(Math.max(1, Math.min(pdf.numPages, Math.trunc(n) || 1)))
    toggle('')
  }
  function step(offset: number) {
    if (count) setMatch((i) => (i + offset + count) % count)
  }
  useEffect(() => {
    if (page > pdf.numPages) setPage(pdf.numPages)
    setMatch(0)
    setCount(0)
    region.current?.scrollTo(0, 0)
  }, [page, pdf, setPage])
  useEffect(() => {
    const obs = new ResizeObserver(([entry]) => resize(entry.contentRect.width))
    obs.observe(region.current!)
    const cancel = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        enable(false)
        toggle('')
      }
    }
    window.addEventListener('keydown', cancel)
    return () => {
      obs.disconnect()
      window.removeEventListener('keydown', cancel)
    }
  }, [])
  function tab(name: string) {
    toggle(menu === name ? '' : name)
  }
  return (
    <>
      <div className="pdf-tools">
        <Button variant="ghost" size="icon" title="目录大纲" onClick={() => tab('tree')}>
          <ListTree />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          title="上一页"
          disabled={page <= 1}
          onClick={() => jump(page - 1)}
        >
          <ChevronLeft />
        </Button>
        <form
          onSubmit={(e) => {
            e.preventDefault()
            jump(Number(new FormData(e.currentTarget).get('page')) || 1)
          }}
        >
          <input
            key={page}
            type="number"
            name="page"
            min={1}
            max={pdf.numPages}
            defaultValue={page}
            aria-label="页码"
            onBlur={(e) => {
              const value = Math.trunc(Number(e.target.value))
              if (value >= 1 && value <= pdf.numPages) jump(value)
              else e.target.value = String(page)
            }}
          />{' '}
          / {pdf.numPages}
        </form>
        <Button
          variant="ghost"
          size="icon"
          title="下一页"
          disabled={page >= pdf.numPages}
          onClick={() => jump(page + 1)}
        >
          <ChevronRight />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          title="缩小"
          disabled={zoom <= 0.5}
          onClick={() => scale(zoom - 0.25)}
        >
          <Minus />
        </Button>
        <button title="适应宽度" onClick={() => scale(1)}>
          {Math.round(zoom * 100)}%
        </button>
        <Button
          variant="ghost"
          size="icon"
          title="放大"
          disabled={zoom >= 3}
          onClick={() => scale(zoom + 0.25)}
        >
          <Plus />
        </Button>
        <Button variant="ghost" size="icon" title="页内查找" onClick={() => tab('search')}>
          <Search />
        </Button>
        <Button size="icon" variant="ghost" title="高亮列表" onClick={() => tab('marks')}>
          <Highlighter />
        </Button>
        <Button
          variant={crop ? 'default' : 'soft'}
          size="sm"
          title="框选截图"
          onClick={() => {
            enable(!crop)
            toggle('')
          }}
        >
          <Crop />
          {crop ? '取消' : '截图'}
        </Button>
      </div>
      {menu === 'search' && (
        <div className="find-box row">
          <input
            className="flex-fill"
            autoFocus
            type="search"
            placeholder="查找本页文字"
            aria-label="查找本页文字"
            value={find}
            onChange={(e) => {
              search(e.target.value)
              setMatch(0)
            }}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.nativeEvent.isComposing) {
                e.preventDefault()
                step(e.shiftKey ? -1 : 1)
              }
            }}
          />
          {find.trim() && (
            <small role="status">
              {count > 1 ? match + 1 + ' / ' + count : '本页匹配 ' + count + ' 处'}
            </small>
          )}
          <Button
            variant="ghost"
            size="icon"
            disabled={count < 2}
            title="上一个匹配"
            onClick={() => step(-1)}
          >
            <ChevronLeft />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            disabled={count < 2}
            title="下一个匹配"
            onClick={() => step(1)}
          >
            <ChevronRight />
          </Button>
        </div>
      )}
      {menu === 'tree' && (
        <div className="pdf-menu">
          {directory.isPending ? (
            <Loading />
          ) : directory.isError ? (
            <Problem error={directory.error} retry={directory.refetch} />
          ) : directory.data?.length ? (
            directory.data.map((item, i) => (
              <button
                key={i}
                style={{ paddingLeft: item.depth * 14 + 12 }}
                onClick={() => jump(item.page)}
              >
                {item.label}
                <small>{item.page}</small>
              </button>
            ))
          ) : (
            <p>此文档没有目录大纲</p>
          )}
        </div>
      )}
      {menu === 'marks' && (
        <div className="pdf-menu">
          {marks.isPending ? (
            <Loading />
          ) : marks.isError ? (
            <Problem error={marks.error} retry={marks.refetch} />
          ) : marks.data?.length ? (
            marks.data.map((mark) => (
              <div key={mark.id} className="row">
                <button onClick={() => jump(mark.page_no)}>
                  第 {mark.page_no} 页 · {mark.selected_text}
                </button>
                <Button
                  title="删除高亮"
                  size="icon"
                  variant="ghost"
                  onClick={() =>
                    api
                      .delete('/highlights/' + mark.id)
                      .then(() => marks.refetch())
                      .catch(showError)
                  }
                >
                  <Trash2 />
                </Button>
              </div>
            ))
          ) : (
            <p>选中一段文字，点击「高亮」来标记。</p>
          )}
        </div>
      )}
      <div ref={region} className="pdf-viewport scroll flex-fill">
        {width > 0 && (
          <PdfPage
            pdf={pdf}
            doc={doc}
            page={page}
            width={Math.floor(Math.max(180, width - 32) * zoom)}
            crop={crop}
            stopCrop={() => enable(false)}
            find={menu === 'search' ? find : ''}
            activeMatch={match}
            onCount={setCount}
          />
        )}
      </div>
    </>
  )
}
