import { useQuery } from '@tanstack/react-query'
import { get, queries } from './client'
import type { Sources } from './sources'
export const taskStatus = { todo: '待办', in_progress: '进行中', done: '已完成' }
export const scopeNames = { daily: '日计划', weekly: '周计划', stage: '阶段计划' }
export type Scope = keyof typeof scopeNames
export type TaskStatus = keyof typeof taskStatus
export interface Task {
  id: number
  title: string
  scheduled_date: string
  estimated_minutes: number | null
  knowledge_point_id: number | null
  created_by: 'user' | 'plan' | 'agent'
  plan_id: number | null
  status: TaskStatus
  completed_at: string | null
}
export interface Plan {
  id: number
  title: string
  plan_scope: Scope
  start_date: string
  end_date: string
  completion_rate: number
  status: 'active' | 'archived'
  created_at: string
}
interface Rate {
  total: number
  done: number
  rate: number | null
}
interface Evidence {
  date: string
  goal: string | null
  exam_date: string | null
  days_to_exam: number | null
  daily_minutes: number
  knowledge: { name: string; mastery_score: number | null }[]
  recent_errors: { error_type: string | null; wrong_count: number }[]
  history: Rate
  focus: string
  available_minutes: Record<string, number>
  sources: Sources
  selected_count?: number
  documents: { name: string; id: number }[]
  previous: Plan | null
}
export interface PlanDetail extends Plan {
  input_snapshot: Evidence
  content_md: string
  tasks: Task[]
}
export interface Timer {
  id: number
  task_id: number | null
  planned_minutes: 25 | 50
  actual_seconds: number
  started_at: string
  ended_at: string | null
  ends_at: string
  status: 'running' | 'aborted' | 'completed'
}
export interface ClockState {
  server_time: string
  today: string
  timezone: string
  running: Timer | null
}
interface Totals {
  seconds: number
  completed: number
  tasks: Rate
}
export interface StudyRecord extends ClockState {
  day: Totals
  week: Totals
  sessions: Timer[]
}
export const usePlans = () => useQuery({ queryKey: ['plans'], queryFn: () => get<Plan[]>('/plans') })
export const useTasks = (start?: string, end?: string) =>
  useQuery({ queryKey: ['tasks', start, end], queryFn: () => get<Task[]>('/tasks', { start, end }) })
export const useClock = () =>
  useQuery({
    queryKey: ['focus'],
    queryFn: () => get<ClockState>('/focus'),
    refetchInterval: (q) => (q.state.data?.running ? 30000 : 60000),
    refetchOnWindowFocus: true,
  })
export const useRecord = () =>
  useQuery({
    queryKey: ['focus', 'record'],
    queryFn: () => get<StudyRecord>('/focus/record'),
    refetchInterval: (q) => (q.state.data?.running ? 15000 : 60000),
  })
export function refreshPlanning() {
  return queries.invalidateQueries({
    predicate: (q) => ['tasks', 'plans', 'focus'].includes(String(q.queryKey[0])),
  })
}
export function dateShift(day: string, difference: number) {
  const date = new Date(day + 'T00:00:00Z')
  date.setUTCDate(date.getUTCDate() + difference)
  return date.toISOString().slice(0, 10)
}
export const weekStart = (day: string) =>
  dateShift(day, -((new Date(day + 'T00:00:00Z').getUTCDay() + 6) % 7))
export const clockText = (seconds: number) =>
  [Math.floor(seconds / 60), seconds % 60].map((v) => String(v).padStart(2, '0')).join(':')
export function duration(sec: number) {
  if (sec < 60) return sec + ' 秒'
  const mins = Math.floor(sec / 60)
  return (mins >= 60 ? Math.floor(mins / 60) + ' 小时 ' : '') + (mins % 60) + ' 分'
}
