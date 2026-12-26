import { useState, type PointerEvent } from 'react'
import type { BBox } from '@/stores/workspace'
import { point } from './geometry'
import '@/styles/overlay.css'
export interface Annotation {
  key: string | number
  rect: BBox
  color: string
  label?: string
  hint?: string
  active?: boolean
  onSelect?: () => void
}
export function NormalizedOverlay({
  items = [],
  onCrop,
}: {
  items?: Annotation[]
  onCrop?: (rect: BBox) => void
}) {
  const [start, begin] = useState<readonly [number, number] | null>(null),
    [box, setBox] = useState<BBox | null>(null)
  const coord = (e: PointerEvent<SVGSVGElement>) =>
    point(e.currentTarget.getBoundingClientRect(), e.clientX, e.clientY)
  function update(e: PointerEvent<SVGSVGElement>): BBox | null {
    if (!start) return null
    const [x, y] = coord(e),
      [a, b] = start
    return [Math.min(x, a), Math.min(y, b), Math.max(x, a), Math.max(y, b)]
  }
  function clear() {
    setBox(null)
    begin(null)
  }
  return (
    <svg
      className={'normalized-layer' + (onCrop ? ' cropping' : '')}
      width="100%"
      height="100%"
      onPointerDown={(e) => {
        if (!onCrop || e.button !== 0) return
        begin(coord(e))
        e.currentTarget.setPointerCapture(e.pointerId)
      }}
      onPointerMove={(e) => {
        if (start) setBox(update(e))
      }}
      onPointerCancel={clear}
      onPointerUp={(e) => {
        const rect = update(e)
        clear()
        if (rect && rect[2] - rect[0] > 0.01 && rect[3] - rect[1] > 0.01) onCrop?.(rect)
      }}
    >
      {items.map(({ key, rect: [x, y, x1, y1], color, label, hint, onSelect, active }) => (
        <g
          key={key}
          className={active ? 'active' : ''}
          style={{
            pointerEvents: !onCrop && onSelect ? 'all' : 'none',
            cursor: onSelect ? 'pointer' : undefined,
          }}
          onClick={onSelect}
          tabIndex={onSelect ? 0 : undefined}
          role={onSelect ? 'button' : undefined}
          aria-label={hint || label}
          onKeyDown={(e) => {
            if (e.key === 'Enter' || e.key === ' ') {
              e.preventDefault()
              onSelect?.()
            }
          }}
        >
          {hint && <title>{hint}</title>}
          <rect
            x={x * 100 + '%'}
            y={y * 100 + '%'}
            width={(x1 - x) * 100 + '%'}
            height={(y1 - y) * 100 + '%'}
            fill={color}
            fillOpacity={label ? (active ? 0.14 : 0.035) : 0.38}
            rx={label ? 6 : 2}
            stroke={label ? color : 'none'}
            strokeWidth={active ? 3 : 1.8}
          />
          {label && (
            <g>
              <circle cx={x * 100 + '%'} cy={y * 100 + '%'} r="11" fill={color} />
              <text
                fill="white"
                x={x * 100 + '%'}
                y={y * 100 + '%'}
                dy="4"
                textAnchor="middle"
                fontSize="12"
              >
                {label}
              </text>
            </g>
          )}
        </g>
      ))}
      {box && (
        <rect
          x={box[0] * 100 + '%'}
          y={box[1] * 100 + '%'}
          width={(box[2] - box[0]) * 100 + '%'}
          height={(box[3] - box[1]) * 100 + '%'}
          fill="#11655822"
          stroke="#116558"
          strokeDasharray="5 3"
        />
      )}
    </svg>
  )
}
