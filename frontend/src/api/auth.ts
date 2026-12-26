import axios from 'axios'
import { useQuery } from '@tanstack/react-query'
import { api, get, clearAccount, sessionChanged } from './client'
export interface Profile {
  target_exam_type: string | null
  target_exam_date: string | null
  target_subjects: string[]
  preferred_style: string | null
  answer_detail: '简短' | '适中' | '详细' | null
  agent_memory_notes: string | null
  daily_study_minutes: number | null
}
export interface Account {
  id: number
  username: string
  email: string | null
  profile: Profile
}
export function useMe() {
  return useQuery<Account | null>({
    queryKey: ['me'],
    queryFn: async () => {
      try {
        return await get<Account>('/auth/me')
      } catch (e) {
        if (axios.isAxiosError(e) && e.response?.status === 401) return null
        throw e
      }
    },
    staleTime: 60000,
  })
}
export async function signOut() {
  await api.post('/auth/logout')
  clearAccount(true)
  sessionChanged()
}
