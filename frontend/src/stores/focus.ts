import { create } from 'zustand'
import type { Timer } from '@/api/planning'
interface TimerState {
  timer: Timer | null
  remaining: number
  sync: (timer: Timer | null, remaining: number) => void
  reset: () => void
}
const initial = { timer: null, remaining: 0 }
export const useFocus = create<TimerState>()((set) => ({
  ...initial,
  sync: (timer, remaining) => set({ timer, remaining }),
  reset: () => set(initial),
}))
