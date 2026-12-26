import { useState } from 'react'
import { ChevronLeft, ChevronRight, Download, Eye, EyeOff, ZoomIn, ZoomOut } from 'lucide-react'
import type { Marked, Submission } from '@/api/grading'
import { NormalizedOverlay } from '@/components/pdf-viewer/NormalizedOverlay'
import { Button } from '@/components/ui/button'
import { Loading, Problem } from '@/components/ui/common'

export function AnnotatedPage({
  job,
  active,
  select,
  page,
  change,
}: {
  job: Submission
  active?: Marked
  select: (m: Marked) => void
  page: number
  change: (p: number) => void
}) {
  const [zoom, scale] = useState(100),
    [visible, toggle] = useState(true),
    [loaded, ready] = useState(''),
    [error, fail] = useState('')
  const pages = job.files.flatMap((f, index) =>
    Array.from({ length: f.pages }, (_, i) => ({ index, num: i + 1, name: f.name })),
  )
  const current = pages[page]
  const url = '/api/grading/' + job.id + '/files/' + current.index,
    src = url + '/' + current.num
  const marks = job.items.filter((i) => i.file_index === current.index && i.page_no === current.num)
  return (
    <div className="grading-canvas">
      <header className="row wrap between">
        <div className="row">
          <Button
            title="上一页"
            variant="ghost"
            size="icon"
            disabled={!page}
            onClick={() => change(page - 1)}
          >
            <ChevronLeft />
          </Button>
          <select aria-label="作业页码" value={page} onChange={(e) => change(Number(e.target.value))}>
            {pages.map((p, i) => (
              <option key={i} value={i}>
                {p.name} · 第 {p.num} 页
              </option>
            ))}
          </select>
          <Button
            title="下一页"
            variant="ghost"
            size="icon"
            disabled={page >= pages.length - 1}
            onClick={() => change(page + 1)}
          >
            <ChevronRight />
          </Button>
        </div>
        <div className="row">
          <Button
            title="缩小"
            size="icon"
            variant="ghost"
            disabled={zoom <= 60}
            onClick={() => scale(zoom - 20)}
          >
            <ZoomOut />
          </Button>
          <button onClick={() => scale(100)}>{zoom}%</button>
          <Button
            title="放大"
            size="icon"
            variant="ghost"
            disabled={zoom >= 240}
            onClick={() => scale(zoom + 20)}
          >
            <ZoomIn />
          </Button>
          <Button
            title={visible ? '隐藏批注' : '显示批注'}
            size="icon"
            variant="ghost"
            onClick={() => toggle(!visible)}
          >
            {visible ? <Eye /> : <EyeOff />}
          </Button>
          <Button asChild title="下载原件" size="icon" variant="ghost">
            <a href={url} download>
              <Download />
            </a>
          </Button>
        </div>
      </header>
      <div className="page-image-scroll scroll" key={src}>
        {error === src ? (
          <Problem error={new Error('原图载入失败，请重试')} retry={() => fail('')} />
        ) : (
          <>
            {loaded !== src && <Loading label="正在载入原图" />}
            <div className="page-image" style={{ width: zoom + '%' }}>
              <img
                src={src}
                alt={current.name + ' 第 ' + current.num + ' 页'}
                onLoad={() => ready(src)}
                onError={() => fail(src)}
              />
              {loaded === src && visible && (
                <>
                  <NormalizedOverlay
                    items={marks.map((m) => ({
                      key: m.id,
                      rect: m.bbox,
                      color: m.judgment === 'correct' ? '#14835d' : '#d03d33',
                      label: m.judgment === 'correct' ? '✓' : m.judgment === 'partial' ? '△' : '✕',
                      hint: '第 ' + m.question_no + ' 题 · ' + m.short_comment,
                      active: m.id === active?.id,
                      onSelect: () => select(m),
                    }))}
                  />
                  {active && (
                    <button
                      className={'mark-bubble ' + active.judgment}
                      onClick={() => select(active)}
                      style={{
                        left: 'clamp(0px,' + active.bbox[0] * 100 + '%,max(0px,100% - 180px))',
                        ...(active.bbox[1] > 0.16
                          ? { bottom: 100 - active.bbox[1] * 100 + '%' }
                          : { top: active.bbox[3] * 100 + '%' }),
                      }}
                    >
                      {active.short_comment}
                    </button>
                  )}
                </>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  )
}
