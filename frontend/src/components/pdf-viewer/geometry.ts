import type { BBox } from '@/stores/workspace'
export const clamp = (value: number) => Math.min(1, Math.max(0, value))
export function point(rect: DOMRect, x: number, y: number) {
  return [clamp((x - rect.left) / rect.width), clamp((y - rect.top) / rect.height)] as const
}
export function normalize(page: DOMRect, rect: DOMRect): BBox {
  return [...point(page, rect.left, rect.top), ...point(page, rect.right, rect.bottom)]
}
export function cropImage(canvas: HTMLCanvasElement, rect: BBox) {
  const [x, y, x1, y1] = rect,
    w = (x1 - x) * canvas.width,
    h = (y1 - y) * canvas.height
  const scale = Math.min(1, 1600 / Math.max(w, h))
  const image = document.createElement('canvas')
  image.width = Math.max(1, w * scale)
  image.height = Math.max(1, h * scale)
  image
    .getContext('2d')!
    .drawImage(canvas, x * canvas.width, y * canvas.height, w, h, 0, 0, image.width, image.height)
  return image.toDataURL('image/png')
}
