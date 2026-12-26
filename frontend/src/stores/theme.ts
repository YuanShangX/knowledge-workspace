import { create } from 'zustand'
import { toast } from 'sonner'

export type Theme = 'light' | 'dark' | 'lake'
export type ThemeMode = Theme | 'system'

const key = 'zhi-theme'
const system = window.matchMedia('(prefers-color-scheme: dark)')

function preference(): ThemeMode {
  try {
    const saved = localStorage.getItem(key)
    if (saved === 'dark' || saved === 'lake' || saved === 'system') return saved
  } catch {
    // Private browsing can disable storage. The current tab can still switch themes.
  }
  return 'light'
}

function apply(mode: ThemeMode) {
  const theme = mode === 'system' ? (system.matches ? 'dark' : 'light') : mode
  const root = document.documentElement
  root.dataset.theme = theme
  const chrome = document.querySelector<HTMLMetaElement>('meta[name="theme-color"]')
  if (chrome) chrome.content = getComputedStyle(root).getPropertyValue('--canvas').trim()
  return { mode, theme }
}

interface Appearance {
  mode: ThemeMode
  theme: Theme
  setMode: (mode: ThemeMode) => void
}

export const useTheme = create<Appearance>((set) => ({
  ...apply(preference()),
  setMode(mode) {
    set(apply(mode))
    try {
      localStorage.setItem(key, mode)
    } catch {
      toast.info('浏览器未允许保存主题，本次切换仅在当前页面生效。')
    }
  },
}))

function onSystemChange() {
  if (useTheme.getState().mode === 'system') useTheme.setState(apply('system'))
}

function onStorage(event: StorageEvent) {
  if ((event.key === key || event.key === null) && event.storageArea === localStorage)
    useTheme.setState(apply(preference()))
}

system.addEventListener('change', onSystemChange)
window.addEventListener('storage', onStorage)
if (import.meta.hot) {
  import.meta.hot.dispose(() => {
    system.removeEventListener('change', onSystemChange)
    window.removeEventListener('storage', onStorage)
  })
}
