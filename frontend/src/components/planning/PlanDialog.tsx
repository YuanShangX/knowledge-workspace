import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Sparkles } from 'lucide-react'
import { toast } from 'sonner'
import { api } from '@/api/client'
import { useMe } from '@/api/auth'
import { dateShift, refreshPlanning, scopeNames, type Scope, type PlanDetail } from '@/api/planning'
import { noSources, useSourceSelection } from '@/api/sources'
import { SourcesPicker } from '@/components/folder-tree/Sources'
import { Modal, Problem } from '@/components/ui/common'
import { Button } from '@/components/ui/button'

export function PlanDialog({
  day,
  original,
  close,
  open,
}: {
  day: string
  original?: PlanDetail
  close: () => void
  open: (id: number) => void
}) {
  const { data: account } = useMe(),
    profile = account?.profile
  const old = original?.input_snapshot
  const sources = useSourceSelection(old?.sources ?? { ...noSources, all_library: true })
  const [scope, set] = useState<Scope>(original?.plan_scope ?? 'daily'),
    [start, change] = useState(original && original.start_date > day ? original.start_date : day)
  const [end, finish] = useState(
    original && original.end_date >= day ? original.end_date : dateShift(day, 13),
  )
  const available = sources.selected && !sources.blocked
  const create = useMutation({
    mutationFn: async (form: FormData) =>
      (
        await api.post<{ id: number; task_count: number }>(
          '/plans',
          {
            ...Object.fromEntries(form),
            ...sources.value,
            plan_scope: scope,
            start_date: start,
            end_date: scope === 'stage' ? end : null,
            daily_minutes: Number(form.get('daily_minutes')),
            replace_plan_id: original?.id ?? null,
          },
          { timeout: 480000 },
        )
      ).data,
    onSuccess: async (data) => {
      await refreshPlanning()
      toast.success('已将 ' + data.task_count + ' 项任务排进待办')
      close()
      open(data.id)
    },
  })
  return (
    <Modal
      title={original ? '调整学习计划' : '生成学习计划'}
      description={
        original
          ? '新计划生成成功后，旧计划将归档。历史记录保留，原计划未完成任务将移出日程。'
          : '根据目标、资料、薄弱点和当前日程生成计划，自动拆成每日待办。'
      }
      open
      wide
      onClose={() => {
        if (!create.isPending) close()
      }}
    >
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault()
          create.mutate(new FormData(e.currentTarget))
        }}
      >
        <fieldset disabled={create.isPending} className="stack">
          <div className="segments">
            {(Object.keys(scopeNames) as Scope[]).map((s) => (
              <button type="button" key={s} aria-pressed={s === scope} onClick={() => set(s)}>
                {scopeNames[s]}
              </button>
            ))}
          </div>
          <div className="form-grid">
            <label className="field">
              计划名称
              <input
                name="title"
                required
                maxLength={255}
                defaultValue={original?.title ?? profile?.target_exam_type ?? ''}
                placeholder="想在哪个方向取得进展？"
              />
            </label>
            <label className="field">
              每天可用分钟数
              <input
                type="number"
                name="daily_minutes"
                required
                min={1}
                max={1440}
                defaultValue={old?.daily_minutes ?? profile?.daily_study_minutes ?? ''}
              />
            </label>
            <label className="field">
              开始日期
              <input
                type="date"
                min={day}
                value={start}
                required
                onChange={(e) => {
                  if (e.target.value) {
                    change(e.target.value)
                    if (end < e.target.value || end > dateShift(e.target.value, 30))
                      finish(dateShift(e.target.value, 13))
                  }
                }}
              />
            </label>
            {scope === 'stage' ? (
              <label className="field">
                结束日期
                <input
                  type="date"
                  required
                  min={start}
                  max={dateShift(start, 30)}
                  value={end}
                  onChange={(e) => finish(e.target.value)}
                />
              </label>
            ) : (
              <label className="field">
                结束日期
                <input type="date" readOnly value={dateShift(start, scope === 'weekly' ? 6 : 0)} />
              </label>
            )}
          </div>
          <label className="field">
            学习重点（选填）
            <textarea
              name="focus"
              maxLength={1000}
              defaultValue={old?.focus}
              placeholder="需要强化的章节、近期错因或时间安排"
            />
          </label>
          <div>
            <strong>学习资料</strong>
            <p>
              <small>已安排的任务会占用当天的可用时长，未填写预计用时的任务不占用预算。</small>
            </p>
          </div>
          <SourcesPicker {...sources} />
        </fieldset>
        {create.isError && <Problem error={create.error} />}
        <div className="row between wrap">
          <small>
            {create.isPending
              ? '正在读取学习状态、检索资料并核对日程…'
              : profile?.target_exam_date
                ? '目标日期 ' + profile.target_exam_date
                : '可在个人设置补充目标考试日期'}
          </small>
          <Button type="submit" disabled={!available} busy={create.isPending}>
            <Sparkles />
            {original ? '更新计划与待办' : '生成并加入待办'}
          </Button>
        </div>
      </form>
    </Modal>
  )
}
