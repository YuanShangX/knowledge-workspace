import { useEffect, useRef } from 'react'
import { useLocation } from 'react-router'
import { toast } from 'sonner'
import { queries } from '@/api/client'
import { refreshLibrary } from '@/api/library'
import { inProgress, type ReviewJob, useReviewJob } from '@/api/reviews'

export function ReviewStatus() {
  const { data: job } = useReviewJob(true)
  const { pathname } = useLocation()
  const previous = useRef<ReviewJob | null>(null)
  useEffect(() => {
    if (job === undefined) return
    const last = previous.current
    previous.current = job
    if (!last || !inProgress(last) || inProgress(job)) return
    if (!job) {
      toast.warning('未找到整理任务，请先检查复习资料列表，再决定是否重新生成')
      void queries.invalidateQueries({ queryKey: ['notes'] })
      return
    }
    if (job.id !== last.id) return
    if (job.status === 'completed') {
      void refreshLibrary()
      void queries.invalidateQueries({ queryKey: ['notes'] })
      if (pathname !== '/reviews') toast.success('笔记已保存，可在「复习资料」中打开')
    } else if (job.status === 'failed' && pathname !== '/reviews') {
      toast.error('复习资料整理失败，可返回「复习资料」查看原因')
    }
  }, [job, pathname])
  return null
}
