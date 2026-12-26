import { Suspense, lazy, useEffect, useState, useRef } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Download, X } from 'lucide-react'
import { type Doc, downloadURL } from '@/api/library'
import { api } from '@/api/client'
import { Button } from '@/components/ui/button'
import { Loading, Problem } from '@/components/ui/common'
import { useWorkspace } from '@/stores/workspace'
const PdfViewer = lazy(() => import('./PdfViewer'))
const Markdown = lazy(() => import('@/components/ui/Markdown'))
export default function Reader({ doc }: { doc: Doc }) {
  const [word, toggle] = useState(false)
  const close = useWorkspace((s) => s.closeDocument)
  return (
    <section className="reader-pane">
      <header className="pane-title">
        <strong className="truncate" title={doc.file_name}>
          {doc.file_name}
        </strong>
        {doc.file_type === 'docx' && (
          <Button size="sm" variant="outline" onClick={() => toggle(!word)}>
            {word ? '分页预览' : 'Word 原文'}
          </Button>
        )}
        <Button asChild variant="ghost" size="icon">
          <a href={downloadURL(doc)} download title="下载原文件">
            <Download />
          </a>
        </Button>
        <Button variant="ghost" size="icon" title="关闭阅读器" onClick={close}>
          <X />
        </Button>
      </header>
      <Suspense fallback={<Loading />}>
        {doc.file_type === 'md' ? (
          <MarkdownReader doc={doc} />
        ) : word ? (
          <Word doc={doc} />
        ) : (
          <PdfViewer doc={doc} />
        )}
      </Suspense>
    </section>
  )
}
function Word({ doc }: { doc: Doc }) {
  const ref = useRef<HTMLDivElement>(null),
    [err, error] = useState<unknown>(),
    [busy, set] = useState(true)
  useEffect(() => {
    const host = document.createElement('div')
    ref.current!.append(host)
    Promise.all([
      import('docx-preview'),
      api.get('/documents/' + doc.id + '/file', { responseType: 'arraybuffer' }),
    ])
      .then(([lib, r]) =>
        lib.renderAsync(r.data, host, undefined, { renderAltChunks: false, ignoreWidth: true }),
      )
      .then(() => set(false))
      .catch(error)
    return () => host.remove()
  }, [doc.id])
  return (
    <div className="scroll flex-fill word-reader" ref={ref}>
      {err ? <Problem error={err} /> : busy ? <Loading /> : null}
    </div>
  )
}
function MarkdownReader({ doc }: { doc: Doc }) {
  const query = useQuery({
    queryKey: ['md', doc.id, doc.updated_at],
    queryFn: async () =>
      (await api.get<string>('/documents/' + doc.id + '/file', { responseType: 'text' })).data,
  })
  if (query.error) return <Problem error={query.error} retry={query.refetch} />
  return (
    <div className="md-reader scroll flex-fill">
      {query.isPending ? (
        <Loading />
      ) : query.data.trim() ? (
        <Markdown text={query.data} />
      ) : (
        <small>这份 Markdown 文档还没有正文。</small>
      )}
    </div>
  )
}
