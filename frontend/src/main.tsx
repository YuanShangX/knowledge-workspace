import { Component, StrictMode, type ReactNode, Suspense, useSyncExternalStore } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter } from 'react-router'
import { Toaster } from 'sonner'
import { queries } from './api/client'
import { App } from './App'
import { useTheme } from './stores/theme'
import { Loading } from './components/ui/common'
import './styles/base.css'

class ErrorBoundary extends Component<{ children: ReactNode }> {
  state = { failed: false }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  render() {
    return this.state.failed ? (
      <div className="center-screen">
        <h2>页面遇到了问题</h2>
        <button className="btn btn-primary" onClick={() => window.location.reload()}>
          重新载入
        </button>
      </div>
    ) : (
      this.props.children
    )
  }
}
const smallScreen = window.matchMedia('(max-width: 779px)')
function watchWidth(notify: () => void) {
  smallScreen.addEventListener('change', notify)
  return () => smallScreen.removeEventListener('change', notify)
}
function Notifications() {
  const narrow = useSyncExternalStore(watchWidth, () => smallScreen.matches)
  const dark = useTheme((state) => state.theme === 'dark')
  return (
    <Toaster
      theme={dark ? 'dark' : 'light'}
      position={narrow ? 'top-center' : 'bottom-center'}
      mobileOffset={{ top: 'calc(14px + env(safe-area-inset-top))' }}
      richColors
      closeButton
    />
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ErrorBoundary>
      <QueryClientProvider client={queries}>
        <BrowserRouter>
          <Suspense fallback={<Loading />}>
            <App />
          </Suspense>
          <Notifications />
        </BrowserRouter>
      </QueryClientProvider>
    </ErrorBoundary>
  </StrictMode>,
)
