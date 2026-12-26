import { useQuery } from '@tanstack/react-query'
import type { BBox } from '@/stores/workspace'
import { get, queries } from './client'
export const jobs = { pending: '排队中', grading: '批改中', completed: '已完成', failed: '批改失败' }
export const judgments = { correct: '正确', wrong: '错误', partial: '部分正确' }
export type Judgment = keyof typeof judgments
export interface Job {
  id: number
  title: string
  subject: string | null
  status: keyof typeof jobs
  file_count: number
  page_count: number
  processed_pages: number
  total_questions: number
  wrong_count: number
  overall_comment: string | null
  created_at: string
}
export interface Marked {
  id: number
  file_index: number
  page_no: number
  question_no: string
  judgment: Judgment
  bbox: BBox
  confidence: number
  needs_review: boolean
  error_type: string | null
  short_comment: string
  detailed_explanation: string
  ocr_question_text: string
  student_answer_text: string
  reference_answer: string
  knowledge_point_id: number | null
  saved_to_wrong_book: boolean
}
export interface Submission extends Job {
  files: { name: string; pages: number; kind: string }[]
  items: Marked[]
}
export const ongoing = (job?: Job) => !!job && (job.status === 'pending' || job.status === 'grading')
export const useSubmissions = () =>
  useQuery({
    queryKey: ['grading'],
    queryFn: () => get<Job[]>('/grading'),
    refetchInterval: (q) => (q.state.data?.some(ongoing) ? 3000 : false),
  })
export const useSubmission = (id: number) =>
  useQuery({
    queryKey: ['grading', id],
    queryFn: () => get<Submission>('/grading/' + id),
    refetchInterval: (q) => (ongoing(q.state.data) ? 2500 : false),
  })
export const refreshGrading = () => queries.invalidateQueries({ queryKey: ['grading'] })
