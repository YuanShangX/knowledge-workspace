import { useQuery } from '@tanstack/react-query'
import { get } from './client'
export interface Source {
  label: string
  url: string
}
export interface EventStage {
  stage: string
  start: string | null
  end: string | null
  note: string | null
  state: 'upcoming' | 'past' | 'current' | 'unknown'
}
export interface Exam {
  id: number
  exam_code: string
  exam_name: string
  cycle: string
  description: string
  subjects: string[]
  timeline: EventStage[]
  days_until: number | null
  next_exam_date: string | null
  checked_on: string
  official_links: Source[]
}
export interface Program {
  id: number
  school_name: string
  college_name: string | null
  study_type: string
  major_code: string | null
  major_name: string
  exam_subjects: string | null
  year: number
  enroll_count: number | null
  count_note: string | null
  retest_score_line: string | null
  min_admit_score: string | null
  avg_admit_score: string | null
  ratio_note: string | null
  source_url: string
  official_links: Source[]
  checked_on: string
}
export interface SearchParams {
  school: string
  major: string
  year?: number
  page: number
  size: number
}
export const useSchedule = () =>
  useQuery({
    queryKey: ['exams'],
    queryFn: () => get<{ today: string; items: Exam[] }>('/exams'),
    refetchInterval: 60000,
    refetchOnWindowFocus: true,
  })
export const usePrograms = (params: SearchParams) =>
  useQuery({
    queryKey: ['programs', params],
    queryFn: () => get<{ total: number; items: Program[]; years: number[] }>('/exams/schools', params),
  })
