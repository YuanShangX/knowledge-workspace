import { BookOpen, CircleCheck, CirclePause, LoaderCircle, OctagonAlert, Square } from 'lucide-react'
import { inProgress, type ReviewJob, useCancelReview } from '@/api/reviews'
import { Button } from '@/components/ui/button'
import { Problem } from '@/components/ui/common'
import '@/styles/reviews.css'

export function ReviewProgress({ job, open }: { job: ReviewJob; open: (id: number) => void }) {
  const cancel = useCancelReview()
  const active = inProgress(job)
  const failed = job.status === 'failed'
  const Icon = active ? LoaderCircle : failed ? OctagonAlert : job.note_id ? CircleCheck : CirclePause
  return (
    <section className={'review-progress ' + job.status} aria-label="整理进度">
      <div className="row wrap">
        <Icon size={21} className={active ? 'spin' : undefined} aria-hidden />
        <div className="flex-fill" role={failed ? 'alert' : 'status'}>
          <strong>{job.title}</strong>
          <p>{job.message}</p>
          {active && <small>可以离开此页继续学习。保持工作台服务运行，稍后回到这里查看结果。</small>}
          {failed && <small>请检查后重新提交。系统不会自动重复生成。</small>}
        </div>
        {job.status === 'running' && (
          <Button
            size="sm"
            variant="outline"
            busy={cancel.isPending}
            onClick={() => cancel.mutate(job.id)}
          >
            <Square />
            停止整理
          </Button>
        )}
        {job.note_id && (
          <Button size="sm" variant="outline" onClick={() => open(job.note_id!)}>
            <BookOpen />
            打开笔记
          </Button>
        )}
      </div>
      {cancel.isError && active && <Problem error={cancel.error} />}
    </section>
  )
}
