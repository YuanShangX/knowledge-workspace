import { type ReactNode, useState } from 'react'
import { NavLink } from 'react-router'
import {
  BookMarked,
  BookOpen,
  CalendarCheck2,
  ChartNoAxesCombined,
  GraduationCap,
  LayoutGrid,
  LibraryBig,
  ListChecks,
  LogOut,
  Network,
  PanelLeft,
  ScanLine,
  Settings2,
} from 'lucide-react'
import { signOut, type Account } from '@/api/auth'
import { unsavedWork } from '@/components/note-editor/draft'
import { showError } from '@/api/client'
import { Button } from '@/components/ui/button'
import { Modal } from '@/components/ui/common'
import { ThemeMenu, ThemeOptions } from '@/components/ui/ThemePicker'
import { useUI } from '@/stores/ui'
import { FocusBadge } from '@/components/planning/FocusBadge'
import { ReviewStatus } from '@/components/reviews/ReviewStatus'
import '@/styles/shell.css'

const destinations = [
  { to: '/workspace', name: '学习工作台', icon: BookOpen, short: '工作台' },
  { to: '/library', name: '资料库', icon: LibraryBig, short: '资料库' },
  { to: '/reviews', name: '复习资料', icon: BookMarked },
  { to: '/knowledge', name: '知识图谱', icon: Network },
  { to: '/practice', name: '练习中心', icon: ListChecks, short: '练习' },
  { to: '/grading', name: '作业批改', icon: ScanLine },
  { to: '/planning', name: '计划与专注', icon: CalendarCheck2, short: '计划' },
  { to: '/exams', name: '考试信息', icon: GraduationCap },
  { to: '/insights', name: '学习画像', icon: ChartNoAxesCombined },
  { to: '/settings', name: '个人设置', icon: Settings2 },
]
export function Shell({ user, children }: { user: Account; children: ReactNode }) {
  const { compact, toggleNav } = useUI()
  const [leaving, confirm] = useState(false)
  const [busy, wait] = useState(false)
  const [warning, warn] = useState('')
  const [allPages, showPages] = useState(false)
  function cancel() {
    if (busy) return
    confirm(false)
    warn('')
  }
  async function exitAccount() {
    wait(true)
    try {
      if (!warning) {
        const remaining = await unsavedWork(user.id)
        if (remaining) {
          warn(remaining)
          return
        }
      }
      await signOut()
    } catch (e) {
      showError(e)
    } finally {
      wait(false)
    }
  }
  return (
    <div className={'app-shell' + (compact ? ' compact' : '')}>
      <aside className="nav-rail">
        <div className="nav-title">
          <img src="/mark.svg" width="32" alt="知屿" />
          <b>知屿</b>
          <Button
            title={compact ? '展开导航' : '折叠导航'}
            size="icon"
            variant="ghost"
            onClick={toggleNav}
          >
            <PanelLeft />
          </Button>
        </div>
        <nav aria-label="主导航">
          {destinations.map(({ to, name, icon: Icon, short }) => (
            <NavLink title={name} aria-label={name} key={to} to={to} data-short={short}>
              <Icon size={19} />
              <span>{name}</span>
            </NavLink>
          ))}
          <button className="all-pages" aria-label="全部功能" onClick={() => showPages(true)}>
            <LayoutGrid size={19} />
            全部
          </button>
        </nav>
        <FocusBadge />
        <ReviewStatus />
        <ThemeMenu />
        <div className="nav-user">
          <NavLink to="/settings" title={user.username}>
            <div className="avatar">{user.username[0]}</div>
            <div>
              <strong>{user.username}</strong>
              <small>{user.profile.target_exam_type || '设置学习目标'}</small>
            </div>
          </NavLink>
          <Button onClick={() => confirm(true)} title="退出登录" size="icon" variant="ghost">
            <LogOut />
          </Button>
        </div>
      </aside>
      <main className="main-view">{children}</main>
      <Modal title="全部功能" open={allPages} onClose={() => showPages(false)}>
        <nav aria-label="全部页面" className="page-picker">
          {destinations.map(({ to, name, icon: Icon }) => (
            <NavLink key={to} to={to} onClick={() => showPages(false)}>
              <Icon size={19} />
              {name}
            </NavLink>
          ))}
        </nav>
        <ThemeOptions compact />
      </Modal>
      <Modal
        open={leaving}
        onClose={cancel}
        title="退出登录"
        description="此账号在所有设备上的登录都会失效。"
      >
        {warning && (
          <p role="alert" className="danger">
            本标签页还有{warning}。继续退出会清除这些内容，建议先返回处理。
          </p>
        )}
        <div className="actions">
          <Button variant="outline" disabled={busy} onClick={cancel}>
            {warning ? '返回处理' : '取消'}
          </Button>
          <Button variant={warning ? 'danger' : 'default'} busy={busy} onClick={exitAccount}>
            {warning ? '放弃草稿并退出' : '确认退出'}
          </Button>
        </div>
      </Modal>
    </div>
  )
}
