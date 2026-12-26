import { useEffect, useState, type RefObject } from 'react'

// PDF.js may split one word into multiple spans. Use offsets into the complete
// page, then map them back to the original text nodes without mutating them.
export function searchRanges(layer: HTMLElement, query: string) {
  const ranges: Range[] = []
  const term = query.trim()
  if (!term) return ranges
  const nodes: { text: Text; start: number }[] = []
  const walker = document.createTreeWalker(layer, NodeFilter.SHOW_TEXT)
  let content = ''
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const text = node as Text
    if (!text.length) continue
    nodes.push({ text, start: content.length })
    content += text.data
  }
  const escaped = term.replace(/[.*+?^$\x7b\x7d()|[\]\\]/g, '\\$&')
  const pattern = new RegExp(escaped, 'giu')
  let cursor = 0
  const at = (i: number) => {
    while (cursor + 1 < nodes.length && nodes[cursor + 1].start <= i) cursor++
    return nodes[cursor]
  }
  for (const result of content.matchAll(pattern)) {
    const start = result.index!
    const end = start + result[0].length
    const first = at(start),
      last = at(end - 1)
    const range = new Range()
    range.setStart(first.text, start - first.start)
    range.setEnd(last.text, end - last.start)
    ranges.push(range)
  }
  return ranges
}

export function usePageSearch(
  layer: RefObject<HTMLDivElement | null>,
  busy: boolean,
  query: string,
  active: number,
  onCount: (n: number) => void,
) {
  const [ranges, update] = useState<Range[]>([])
  useEffect(() => {
    const current = layer.current
    if (!current || busy) return
    const found = searchRanges(current, query)
    update(found)
    onCount(found.length)
    if (typeof Highlight !== 'undefined' && CSS.highlights) {
      const all = new Highlight()
      for (const range of found) all.add(range)
      CSS.highlights.set('pdf-find', all)
      return () => {
        CSS.highlights.delete('pdf-find')
      }
    }
    // Older browsers still show the matched text segments.
    for (const r of found) r.startContainer.parentElement?.classList.add('found')
    return () => current.querySelectorAll('.found').forEach((el) => el.classList.remove('found'))
  }, [layer, busy, query, onCount])
  useEffect(() => {
    const range = ranges[active]
    if (!range || busy || !range.startContainer.isConnected) return
    const viewport = layer.current?.closest('.pdf-viewport')
    if (viewport) {
      const box = viewport.getBoundingClientRect(),
        rect = range.getBoundingClientRect()
      if (rect.top < box.top || rect.bottom > box.bottom)
        viewport.scrollTop += rect.top - box.top - box.height / 3
      if (rect.left < box.left || rect.right > box.right)
        viewport.scrollLeft += rect.left - box.left - box.width / 3
    }
    if (typeof Highlight !== 'undefined' && CSS.highlights) {
      CSS.highlights.set('pdf-current', new Highlight(range))
      return () => {
        CSS.highlights.delete('pdf-current')
      }
    }
  }, [layer, busy, ranges, active])
}
