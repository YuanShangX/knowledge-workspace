import { lazy } from 'react'
import { Navigate, Route, Routes } from 'react-router'
import { useMe } from '@/api/auth'
import { Loading, Problem } from '@/components/ui/common'
import { Shell } from '@/components/layout/Shell'
import { Login } from '@/pages/Login'
const Settings = lazy(() => import('@/pages/Settings').then((m) => ({ default: m.Settings })))
const Library = lazy(() => import('@/pages/Library').then((m) => ({ default: m.Library })))
const LibraryProvider = lazy(() =>
  import('@/components/folder-tree/LibraryProvider').then((m) => ({ default: m.LibraryProvider })),
)

const Workspace = lazy(() => import('@/pages/Workspace'))
const Reviews = lazy(() => import('@/pages/Reviews'))
const Knowledge = lazy(() => import('@/pages/Knowledge'))
const Practice = lazy(() => import('@/pages/Practice'))
const Grading = lazy(() => import('@/pages/Grading'))
const Planning = lazy(() => import('@/pages/Planning'))
const Exams = lazy(() => import('@/pages/Exams'))
const Insights = lazy(() => import('@/pages/Insights'))
export function App() {
  const me = useMe()
  if (me.isPending)
    return (
      <div className="center-screen">
        <Loading label="正在打开工作台" />
      </div>
    )
  if (me.isError)
    return (
      <div className="center-screen">
        <Problem error={me.error} retry={me.refetch} />
      </div>
    )
  if (!me.data)
    return (
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Login key="register" register />} />
        <Route path="*" element={<Navigate to="/login" replace />} />
      </Routes>
    )
  return (
    <Shell key={me.data.id} user={me.data}>
      <LibraryProvider>
        <Routes>
          <Route path="/library" element={<Library />} />
          <Route path="/workspace" element={<Workspace />} />
          <Route path="/register" element={<Navigate to="/settings" replace />} />
          <Route path="/reviews" element={<Reviews />} />
          <Route path="/knowledge" element={<Knowledge />} />
          <Route path="/practice" element={<Practice />} />
          <Route path="/grading" element={<Grading />} />
          <Route path="/planning" element={<Planning />} />
          <Route path="/exams" element={<Exams />} />
          <Route path="/insights" element={<Insights />} />
          <Route path="/settings" element={<Settings user={me.data} />} />
          <Route path="*" element={<Navigate to="/library" replace />} />
        </Routes>
      </LibraryProvider>
    </Shell>
  )
}
