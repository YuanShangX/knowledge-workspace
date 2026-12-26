import { useMutation, useQuery } from '@tanstack/react-query'
import { api, queries } from './client'
import type { Sources } from './sources'

interface ReviewRequest extends Sources {
  title: string
  focus: string
  session_id: number | null
  target_folder_id: number | null
  kind: 'review' | 'overview'
}
export interface ReviewJob {
  id: string
  title: string
  status: 'running' | 'saving' | 'completed' | 'failed' | 'cancelled'
  message: string
  note_id: number | null
}
const queryKey = ['review-job']
const channel = new BroadcastChannel('zhi-reviews')
const reload = () => queries.invalidateQueries({ queryKey })
channel.onmessage = () => void reload()

export function inProgress(job: ReviewJob | null | undefined) {
  return job?.status === 'running' || job?.status === 'saving'
}

// Only the shell polls. Other views share its cache and refresh when opened.
export function useReviewJob(watch = false) {
  return useQuery({
    queryKey,
    queryFn: async ({ signal }) =>
      (await api.get<ReviewJob | null>('/reviews/jobs/current', { signal })).data,
    staleTime: 0,
    refetchOnWindowFocus: 'always',
    refetchInterval: (q) => (watch && inProgress(q.state.data) ? (q.state.error ? 8000 : 1800) : false),
  })
}

function publish(job: ReviewJob) {
  // An older poll can still be in flight when start or cancel returns.
  void queries.cancelQueries({ queryKey })
  queries.setQueryData(queryKey, job)
  channel.postMessage('refresh')
}

export function useStartReview() {
  return useMutation({
    mutationFn: async (request: ReviewRequest) =>
      (await api.post<ReviewJob>('/reviews/jobs', request)).data,
    onSuccess: publish,
    onError: reload,
  })
}

export function useCancelReview() {
  return useMutation({
    mutationFn: async (id: string) =>
      (await api.post<ReviewJob>('/reviews/jobs/' + id + '/cancel')).data,
    onSuccess: publish,
    onError: reload,
  })
}
