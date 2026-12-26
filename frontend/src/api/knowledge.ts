import { useQuery } from '@tanstack/react-query'
import { get, queries } from './client'
export interface Point {
  id: number
  name: string
  subject: string | null
  description: string | null
  folder_id: number | null
  parent_id: number | null
  related_doc_ids: number[]
  mastery_score: number | null
  practice_count: number
  wrong_count: number
  last_studied_at: string | null
  last_reviewed_at: string | null
  ai_evaluation: string | null
}
export interface Topic {
  name: string
  description: string
  parent_name: string | null
  document_ids: number[]
}
export const useKnowledge = () =>
  useQuery({ queryKey: ['knowledge'], queryFn: () => get<Point[]>('/knowledge') })
export const refreshPoints = () => queries.invalidateQueries({ queryKey: ['knowledge'] })
export function pointPath(all: Point[], id: number | null) {
  const path: Point[] = []
  let current = all.find((n) => n.id === id)
  while (current && path.length < all.length) {
    path.unshift(current)
    const next = current.parent_id
    current = all.find((n) => n.id === next)
  }
  return path
}
