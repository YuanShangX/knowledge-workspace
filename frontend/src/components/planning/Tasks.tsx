import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Link } from 'react-router'
import { toast } from 'sonner'
import { BookOpenCheck, Pencil, Plus, Timer, Trash2 } from 'lucide-react'
import { api, showError } from '@/api/client'
import { useKnowledge } from '@/api/knowledge'
import { refreshPlanning, taskStatus, type Task, type Plan } from '@/api/planning'
import { useFocus } from '@/stores/focus'
import { Button } from '@/components/ui/button'
import { Modal, Problem, Empty } from '@/components/ui/common'
import { PointSelect } from '@/components/knowledge/PointForm'

export function TaskForm({ task, day, close }: { task?: Task; day: string; close: () => void }) {
  const [point, set] = useState(task?.knowledge_point_id ?? null)
  const save = useMutation({
    mutationFn: async (form: FormData) => {
      const values = {
        ...Object.fromEntries(form),
        estimated_minutes: Number(form.get('estimated_minutes')) || null,
        knowledge_point_id: point,
      }
      return task ? api.patch('/tasks/' + task.id, values) : api.post('/tasks', values)
    },
    onSuccess: async () => {
      await refreshPlanning()
      toast.success(task ? '待办已更新' : '已添加待办')
      close()
    },
  })
  return (
    <Modal title={task ? '编辑待办' : '新建待办'} open onClose={close}>
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault()
          save.mutate(new FormData(e.currentTarget))
        }}
      >
        <label className="field">
          任务内容
          <input name="title" required maxLength={255} autoFocus defaultValue={task?.title} />
        </label>
        <div className="form-grid">
          <label className="field">
            执行日期
            <input
              type="date"
              required
              name="scheduled_date"
              defaultValue={task?.scheduled_date || day}
            />
          </label>
          <label className="field">
            预计用时（分钟）
            <input
              name="estimated_minutes"
              type="number"
              min={1}
              max={1440}
              placeholder="选填"
              defaultValue={task?.estimated_minutes ?? ''}
            />
          </label>
        </div>
        <PointSelect value={point} set={set} />
        {task && (
          <label className="field">
            进度
            <select name="status" defaultValue={task.status}>
              {Object.entries(taskStatus).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        )}
        {save.isError && <Problem error={save.error} />}
        <div className="actions">
          <Button variant="outline" onClick={close}>
            取消
          </Button>
          <Button type="submit" busy={save.isPending}>
            保存待办
          </Button>
        </div>
      </form>
    </Modal>
  )
}

function TaskRow({ task: t, plan, choose }: { task: Task; plan?: Plan; choose?: (id: number) => void }) {
  const [dialog, set] = useState(''),
    { data: points = [] } = useKnowledge(),
    running = useFocus((s) => s.timer)
  const [saving, optimistic] = useState<boolean | null>(null)
  const done = saving ?? t.status === 'done',
    point = points.find((p) => p.id === t.knowledge_point_id),
    archived = plan?.status === 'archived'
  const mutation = useMutation({
    mutationFn: (op: 'delete' | 'done' | 'todo') =>
      op === 'delete' ? api.delete('/tasks/' + t.id) : api.patch('/tasks/' + t.id, { status: op }),
    onSuccess: async (_, op) => {
      await refreshPlanning()
      set('')
      if (op === 'delete') toast.success('待办已删除')
    },
    onError: showError,
    onSettled: () => optimistic(null),
  })
  return (
    <div className={'task-item row' + (done ? ' done' : '')}>
      <input
        type="checkbox"
        checked={done}
        disabled={archived || mutation.isPending}
        onChange={(e) => {
          optimistic(e.target.checked)
          mutation.mutate(e.target.checked ? 'done' : 'todo')
        }}
        aria-label={(done ? '重新打开 ' : '完成 ') + t.title}
      />
      <div className="flex-fill">
        <strong>{t.title}</strong>
        <div className="row wrap">
          <small>
            {taskStatus[t.status]} · {t.estimated_minutes ? t.estimated_minutes + ' 分钟' : '未估时'}
          </small>
          {point && (
            <Link to={'/practice?point=' + point.id} title="练习这个知识点">
              {point.name}
            </Link>
          )}
          {t.plan_id ? (
            <Link to={'/planning?plan=' + t.plan_id}>{plan?.title || '来自学习计划'}</Link>
          ) : (
            <small>{t.created_by === 'agent' ? '伴学助手' : '手动添加'}</small>
          )}
        </div>
      </div>
      {!archived && (
        <div className="task-actions row">
          {choose && !done && !running && (
            <Button title="绑定到番茄钟" variant="ghost" size="icon" onClick={() => choose(t.id)}>
              <Timer />
            </Button>
          )}
          <Button variant="ghost" title="编辑待办" size="icon" onClick={() => set('edit')}>
            <Pencil />
          </Button>
          <Button title="删除待办" variant="ghost" size="icon" onClick={() => set('delete')}>
            <Trash2 />
          </Button>
        </div>
      )}
      {dialog === 'edit' && <TaskForm day={t.scheduled_date} task={t} close={() => set('')} />}
      {dialog === 'delete' && (
        <Modal
          title="删除待办"
          open
          description={'确认删除「' + t.title + '」？已有的专注记录会保留。'}
          onClose={() => set('')}
        >
          <div className="actions">
            <Button variant="outline" onClick={() => set('')}>
              取消
            </Button>
            <Button variant="danger" busy={mutation.isPending} onClick={() => mutation.mutate('delete')}>
              确认删除
            </Button>
          </div>
        </Modal>
      )}
    </div>
  )
}
export function TaskList({
  tasks,
  plans,
  choose,
  day,
}: {
  tasks: Task[]
  plans: Plan[]
  choose?: (id: number) => void
  day?: string
}) {
  const [add, show] = useState(false)
  return (
    <section className="panel task-list">
      <div className="row between wrap">
        <h2 className="row">
          <BookOpenCheck size={19} />
          {day ? '当日待办' : '计划任务'}
          <small>
            {tasks.filter((t) => t.status === 'done').length} / {tasks.length}
          </small>
        </h2>
        {day && (
          <Button variant="outline" size="sm" onClick={() => show(true)}>
            <Plus />
            新建待办
          </Button>
        )}
      </div>
      {!tasks.length ? (
        <Empty title="暂时没有待办" hint="可以手动添加，或从学习计划拆分任务。" icon={BookOpenCheck} />
      ) : (
        tasks.map((t, i) => (
          <div key={t.id}>
            {!day && tasks[i - 1]?.scheduled_date !== t.scheduled_date && (
              <h4 className="task-day">{t.scheduled_date}</h4>
            )}
            <TaskRow task={t} plan={plans.find((p) => p.id === t.plan_id)} choose={choose} />
          </div>
        ))
      )}
      {day && add && <TaskForm day={day} close={() => show(false)} />}
    </section>
  )
}
