import { queries } from './client'
import { refreshPoints } from './knowledge'
import { refreshInsights } from './learning'
export const kinds = {
  single: '单选题',
  multiple: '多选题',
  judge: '判断题',
  short: '简答题',
  calc: '计算题',
}
export const levels = { easy: '基础', medium: '进阶', hard: '挑战' }
export type Kind = keyof typeof kinds
export type Level = keyof typeof levels
export interface Mark {
  id: number
  answer: string
  is_correct: boolean
  score: number
  feedback: string
  correct_answer: string
  explanation_md: string
  created_at: string
}
export interface Question {
  grading?: boolean
  id: number
  knowledge_point_id: number | null
  question_type: Kind
  difficulty: Level
  stem_md: string
  options: string[]
  created_at: string
  attempts: number
  last_result?: Mark | null
}
export interface Paper {
  id: number
  title: string
  subject: string | null
  status: 'draft' | 'completed'
  count: number
  total_score: number
  obtained_score: number | null
  created_at: string
  submitted_at: string | null
}
export interface Sheet extends Paper {
  grading?: boolean
  items: (Question & { score: number; result: Mark | null })[]
}
export interface Bank {
  papers: Paper[]
  questions: Question[]
}
export interface Wrong {
  id: number
  knowledge_point_id: number | null
  question_id: number | null
  snapshot: {
    stem_md: string
    options?: string[]
    correct_answer?: string
    explanation_md?: string
    feedback?: string
    submission_id?: number
  }
  answer: string | null
  error_type: string
  wrong_count: number
  review_count: number
  is_mastered: boolean
  last_wrong_at: string
}
export function refreshPractice() {
  return Promise.all([
    queries.invalidateQueries({ queryKey: ['practice'] }),
    refreshPoints(),
    refreshInsights(),
  ])
}
export const labelOf = (i: number) => String.fromCharCode(65 + i)
