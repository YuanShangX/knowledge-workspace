import { useEffect, useRef } from 'react'
import { Link } from 'react-router'
import { Timer } from 'lucide-react'
import { toast } from 'sonner'
import { clockText, refreshPlanning, useClock } from '@/api/planning'
import { useFocus } from '@/stores/focus'

export function FocusBadge() {
  const { data, dataUpdatedAt } = useClock()
  const { timer, remaining, sync } = useFocus()
  const notified = useRef(0)
  useEffect(() => () => useFocus.getState().reset(), [])
  useEffect(() => {
    const current = data?.running
    if (!current) {
      sync(null, 0)
      return
    }
    const left = Date.parse(current.ends_at) - Date.parse(data.server_time)
    function tick() {
      if (!current) return
      const secs = Math.max(0, Math.ceil((left - (Date.now() - dataUpdatedAt)) / 1000))
      sync(current, secs)
      if (!secs && notified.current !== current.id) {
        notified.current = current.id
        toast.success('本次专注已完成，休息一下吧')
        void refreshPlanning()
      }
    }
    tick()
    const interval = window.setInterval(tick, 1000)
    document.addEventListener('visibilitychange', tick)
    return () => {
      window.clearInterval(interval)
      document.removeEventListener('visibilitychange', tick)
    }
  }, [data, dataUpdatedAt, sync])
  if (!timer) return null
  return (
    <Link to="/planning" className="focus-badge" title="返回番茄钟">
      <Timer size={17} />
      <b>{clockText(remaining)}</b>
    </Link>
  )
}
