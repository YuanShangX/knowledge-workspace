import { GlobalWorkerOptions, getDocument, type PDFDocumentProxy } from 'pdfjs-dist'
import worker from 'pdfjs-dist/build/pdf.worker.min.mjs?url'
GlobalWorkerOptions.workerSrc = worker
export function loadPdf(id: number) {
  return getDocument({
    url: '/api/documents/' + id + '/preview',
    withCredentials: true,
    cMapUrl: '/pdf-assets/cmaps/',
    cMapPacked: true,
    standardFontDataUrl: '/pdf-assets/standard_fonts/',
    wasmUrl: '/pdf-assets/wasm/',
    iccUrl: '/pdf-assets/iccs/',
  })
}
export interface Outline {
  label: string
  page: number
  depth: number
}
export async function outline(pdf: PDFDocumentProxy) {
  const list: Outline[] = []
  async function visit(nodes: Awaited<ReturnType<PDFDocumentProxy['getOutline']>>, depth: number) {
    for (const node of nodes || []) {
      const dst = typeof node.dest === 'string' ? await pdf.getDestination(node.dest) : node.dest
      if (dst?.[0] != null) {
        const i = typeof dst[0] === 'number' ? dst[0] : await pdf.getPageIndex(dst[0])
        list.push({ label: node.title, page: i + 1, depth })
      }
      await visit(node.items, depth + 1)
    }
  }
  await visit(await pdf.getOutline(), 0)
  return list
}
