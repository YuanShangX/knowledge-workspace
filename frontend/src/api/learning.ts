import { useQuery } from '@tanstack/react-query'
import { get, queries } from './client'

export interface Evidence {
  start: string
  end: string
  days: number
  knowledge_points: number
  assessed_points: number
  average_mastery: number | null
  lowest_mastery: {
    name: string
    subject: string | null
    mastery_score: number
    practice_count: number
    wrong_count: number
  }[]
  practice_attempts: number
  fully_correct: number
  wrong_questions: number
  unresolved: number
  top_error_types: { name: string; count: number; unresolved: number }[]
  focus_seconds: number
  focus_completed: number
  tasks: { total: number; done: number; rate: number | null }
}
export interface Assessment {
  summary: string
  limitations: string
  evidence: string[]
  actions: string[]
  generated_at: string
  evidence_snapshot: Evidence
}
export function useInsights(days: number) {
  return useQuery({
    queryKey: ['insights', days],
    queryFn: () =>
      get<{ stage_report: Assessment | null; evidence: Evidence }>('/learning/memory', { days }),
    staleTime: 0,
    refetchOnWindowFocus: true,
  })
}
export function refreshInsights() {
  return queries.invalidateQueries({ queryKey: ['insights'] })
}
