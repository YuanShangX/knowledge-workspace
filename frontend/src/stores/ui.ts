import { create } from 'zustand'
import { persist } from 'zustand/middleware'
interface UI {
  compact: boolean
  toggleNav: () => void
}
export const useUI = create<UI>()(
  persist((set) => ({ compact: false, toggleNav: () => set((s) => ({ compact: !s.compact })) }), {
    name: 'zhi-layout',
  }),
)
