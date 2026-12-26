import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { toast } from 'sonner'
import { Sparkles, Trash2 } from 'lucide-react'
import { api } from '@/api/client'
import { refreshInsights, type Assessment } from '@/api/learning'
import { Button } from '@/components/ui/button'
import { Modal, Problem } from '@/components/ui/common'
import { dateTime } from '@/lib/utils'
import { Metrics } from './Statistics'

export function Report({ report }: { report: Assessment }) {
  const [confirm, show] = useState(false)
  const clear = useMutation({
    mutationFn: () => api.delete('/learning/evaluate'),
    onSuccess: async () => {
      await refreshInsights()
      show(false)
      toast.success('已删除阶段评价')
    },
  })
  const d = report.evidence_snapshot
  return (
    <section className="panel stack stage-report">
      <div className="row between wrap">
        <h2 className="row">
          <Sparkles size={18} />
          最近一次阶段评价
        </h2>
        <div className="row">
          <small>
            {dateTime(report.generated_at)} · {d.days} 天
          </small>
          <Button size="icon" variant="ghost" title="删除阶段评价" onClick={() => show(true)}>
            <Trash2 />
          </Button>
        </div>
      </div>
      <p>{report.summary}</p>
      <div className="form-grid">
        <div>
          <h3>判断依据</h3>
          <ul>
            {report.evidence.map((s, i) => (
              <li key={i}>{s}</li>
            ))}
          </ul>
        </div>
        <div>
          <h3>下一步建议</h3>
          <ul>
            {report.actions.map((s, i) => (
              <li key={i}>{s}</li>
            ))}
          </ul>
        </div>
      </div>
      <p className="report-limit">{report.limitations}</p>
      <details>
        <summary>
          生成时的数据 · {d.start} 至 {d.end}
        </summary>
        <Metrics data={d} />
        <small>
          错题 {d.wrong_questions} 道，其中 {d.unresolved} 道待巩固。统计快照不会随之后的学习活动更新。
        </small>
      </details>
      {confirm && (
        <Modal
          open
          title="删除阶段评价"
          description="删除后，后续伴学不会再读取这份报告。原始学习记录仍会保留。"
          onClose={() => show(false)}
        >
          {clear.error && <Problem error={clear.error} />}
          <div className="actions">
            <Button variant="outline" onClick={() => show(false)}>
              取消
            </Button>
            <Button variant="danger" busy={clear.isPending} onClick={() => clear.mutate()}>
              确认删除
            </Button>
          </div>
        </Modal>
      )}
    </section>
  )
}
