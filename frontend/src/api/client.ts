import axios from 'axios'
import { QueryClient } from '@tanstack/react-query'
import { toast } from 'sonner'

export const headers = { 'X-Requested-With': 'KnowledgeWorkspace' }
export const api = axios.create({ baseURL: '/api', timeout: 30000, withCredentials: true, headers })
// Results of long-running mutations must never open a resource or refill the
// query cache after the user has signed out or switched accounts.
let accountRequests = new AbortController()
api.interceptors.request.use(
  (config) => {
    const signal = accountRequests.signal
    config.signal =
      config.signal instanceof AbortSignal ? AbortSignal.any([signal, config.signal]) : signal
    return config
  },
  undefined,
  { synchronous: true },
)
export const queries = new QueryClient({
  defaultOptions: { queries: { retry: false, staleTime: 20000, refetchOnWindowFocus: false } },
})
const sessions = new BroadcastChannel('zhi-session')
sessions.onmessage = () => window.location.reload()
export function sessionChanged() {
  sessions.postMessage('refresh')
}
export function clearAccount(discardDrafts = false) {
  accountRequests.abort()
  accountRequests = new AbortController()
  const uid = queries.getQueryData<{ id: number }>(['me'])?.id
  if (uid && discardDrafts) {
    for (const key of Object.keys(sessionStorage)) {
      if (key.startsWith('zhi-answer:' + uid + '/') || key.startsWith('zhi-note:' + uid + ':'))
        sessionStorage.removeItem(key)
    }
  }
  queries.setQueryData(['me'], null)
  queries.removeQueries({ predicate: (q) => q.queryKey[0] !== 'me' })
  queries.getMutationCache().clear()
}
export function errorText(e: unknown): string {
  if (axios.isAxiosError(e)) {
    if (typeof e.response?.data?.detail === 'string') return e.response.data.detail
    if (e.code === 'ECONNABORTED') return '等待超时，请稍后重试'
    if (!e.response || e.response.status >= 500) return '服务暂时不可用，请检查连接后重试'
    return '操作未完成，请检查输入后重试'
  }
  return e instanceof Error ? e.message : '操作失败，请重试'
}
export const showError = (e: unknown) => {
  toast.error(errorText(e))
}
api.interceptors.response.use(
  (r) => r,
  (e) => {
    if (
      axios.isAxiosError(e) &&
      e.response?.status === 401 &&
      !['/auth/me', '/auth/login'].includes(e.config?.url ?? '')
    ) {
      clearAccount()
    }
    return Promise.reject(e)
  },
)
export async function get<T>(url: string, params?: object): Promise<T> {
  return (await api.get<T>(url, { params })).data
}
