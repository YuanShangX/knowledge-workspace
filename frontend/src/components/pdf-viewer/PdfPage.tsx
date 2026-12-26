import { useEffect, useRef, useState, type CSSProperties } from 'react'
import { TextLayer, type PDFDocumentProxy, type RenderTask } from 'pdfjs-dist'
import { Highlighter, MessageCircle, NotebookPen } from 'lucide-react'
import { toast } from 'sonner'
import { useQuery } from '@tanstack/react-query'
import { api, get, queries, showError } from '@/api/client'
import { type Doc } from '@/api/library'
import { appendMarkdown, type Highlight } from '@/api/notes'
import { useWorkspace, type BBox } from '@/stores/workspace'
import { Button } from '@/components/ui/button'
import { Loading, Problem } from '@/components/ui/common'
import { NormalizedOverlay, type Annotation } from './NormalizedOverlay'
import { normalize, cropImage } from './geometry'
import { usePageSearch } from './pageSearch'

interface Selection {
  text: string
  boxes: BBox[]
  left: number
  top: number
}
interface Props {
  pdf: PDFDocumentProxy
  doc: Doc
  page: number
  width: number
  crop: boolean
  stopCrop: () => void
  find: string
  activeMatch: number
  onCount: (n: number) => void
}
export function PdfPage({ pdf, doc, page, width, crop, stopCrop, find, activeMatch, onCount }: Props) {
  const container = useRef<HTMLDivElement>(null),
    canvas = useRef<HTMLCanvasElement>(null),
    texts = useRef<HTMLDivElement>(null)
  const [selection, select] = useState<Selection | null>(null),
    [error, fail] = useState<unknown>(),
    [height, size] = useState(0),
    [busy, loading] = useState(true)
  const ask = useWorkspace((s) => s.ask)
  const source = { document_id: doc.id, page_no: page, name: doc.file_name }
  const marksUrl = '/documents/' + doc.id + '/highlights'
  const marks = useQuery({ queryKey: [marksUrl], queryFn: () => get<Highlight[]>(marksUrl) })
  useEffect(() => {
    let cancelled = false,
      task: RenderTask | undefined,
      layer: TextLayer | undefined
    if (width < 1) return
    const target = canvas.current!,
      text = texts.current!
    async function draw() {
      loading(true)
      select(null)
      fail(null)
      text.replaceChildren()
      const sheet = await pdf.getPage(page)
      if (cancelled) return
      const base = sheet.getViewport({ scale: 1 })
      const viewport = sheet.getViewport({ scale: width / base.width })
      const dpr = Math.min(
        window.devicePixelRatio || 1,
        2,
        Math.sqrt(14000000 / (width * viewport.height)),
      )
      target.width = width * dpr
      target.height = viewport.height * dpr
      size(viewport.height)
      text.style.setProperty('--scale-factor', String(viewport.scale))
      text.style.setProperty('--total-scale-factor', String(viewport.scale))
      task = sheet.render({ canvas: target, viewport, transform: [dpr, 0, 0, dpr, 0, 0] })
      await task.promise
      if (cancelled) return
      layer = new TextLayer({ container: text, viewport, textContentSource: sheet.streamTextContent() })
      await layer.render()
      if (!cancelled) loading(false)
    }
    draw().catch((e) => {
      if (!cancelled) {
        fail(e)
        loading(false)
      }
    })
    return () => {
      cancelled = true
      task?.cancel()
      layer?.cancel()
    }
  }, [page, pdf, width])
  usePageSearch(texts, busy, find, activeMatch, onCount)
  function selected() {
    const value = window.getSelection(),
      node = container.current!
    if (
      !value ||
      !value.rangeCount ||
      !value.toString().trim() ||
      !node.contains(value.anchorNode) ||
      !node.contains(value.focusNode)
    ) {
      select(null)
      return
    }
    const range = value.getRangeAt(0),
      bounds = node.getBoundingClientRect()
    const boxes = Array.from(range.getClientRects())
      .map((r) => normalize(bounds, r))
      .filter(([x, y, a, b]) => a > x && b > y)
    if (boxes.length) {
      const rect = range.getBoundingClientRect()
      select({
        text: value.toString(),
        boxes,
        left: Math.min(window.innerWidth - 240, Math.max(10, rect.left)),
        top: rect.top > 60 ? rect.top - 49 : rect.bottom + 8,
      })
    }
  }
  function clear() {
    select(null)
    window.getSelection()?.removeAllRanges()
  }
  async function highlight() {
    if (!selection) return
    await api.post(marksUrl, { page_no: page, selected_text: selection.text, rects: selection.boxes })
    clear()
    void queries.invalidateQueries({ queryKey: [marksUrl] })
  }
  async function excerpt() {
    if (!selection) return
    const text =
      '> ' +
      selection.text.replaceAll('\n', '\n> ') +
      '\n>\n> ——《' +
      doc.file_name +
      '》第 ' +
      page +
      ' 页'
    await appendMarkdown(text, doc.folder_id)
    clear()
    toast.success('已摘录到笔记')
  }
  const items: Annotation[] = (marks.data ?? [])
    .filter((h) => h.page_no === page)
    .flatMap((h) =>
      h.rects.map((rect, i) => ({
        key: h.id + '-' + i,
        rect,
        color: { yellow: '#ffcf33', pink: '#ff8eb1', mint: '#72dda7' }[h.color],
      })),
    )
  return (
    <div
      ref={container}
      className="pdf-sheet"
      style={{ width, height: height || undefined } as CSSProperties}
    >
      <canvas ref={canvas} />
      <div
        className="textLayer"
        ref={texts}
        onPointerDown={() => select(null)}
        onMouseUp={selected}
        onKeyUp={selected}
      />
      <NormalizedOverlay
        items={items}
        onCrop={
          crop
            ? (rect) => {
                ask({ ...source, image: cropImage(canvas.current!, rect) })
                stopCrop()
              }
            : undefined
        }
      />
      {error ? <Problem error={error} /> : busy ? <Loading label="正在渲染页面" /> : null}
      {selection && !crop && (
        <div
          className="selection-bar"
          style={{ left: selection.left, top: selection.top }}
          onMouseDown={(e) => e.preventDefault()}
        >
          <Button
            size="sm"
            variant="ghost"
            onClick={() => {
              ask({ ...source, text: selection.text })
              clear()
            }}
          >
            <MessageCircle />问 AI
          </Button>
          <Button size="sm" variant="ghost" onClick={() => excerpt().catch(showError)}>
            <NotebookPen />
            摘录
          </Button>
          <Button size="sm" variant="ghost" onClick={() => highlight().catch(showError)}>
            <Highlighter />
            高亮
          </Button>
        </div>
      )}
    </div>
  )
}
