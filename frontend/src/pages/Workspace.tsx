import { useEffect, lazy, Suspense, useState } from 'react'
import { Panel, PanelGroup, PanelResizeHandle } from 'react-resizable-panels'
import { Link } from 'react-router'
import { BookOpen, LibraryBig, PanelLeft, PanelRight } from 'lucide-react'
import { Tree } from '@/components/folder-tree/Tree'
import { NewNote } from '@/components/note-editor/NewNote'

import { Button } from '@/components/ui/button'
import { Loading, Problem, Empty } from '@/components/ui/common'
import { useLibrary } from '@/api/library'
import { useWorkspace } from '@/stores/workspace'
import '@/styles/workspace.css'
const ChatPanel = lazy(() => import('@/components/chat-panel/ChatPanel'))
const NotePanel = lazy(() => import('@/components/note-editor/NotePanel'))
const Reader = lazy(() => import('@/components/pdf-viewer/Reader'))

export default function Workspace() {
  const { data, isPending, error, refetch } = useLibrary()
  const { documentId, noteId, chatOpen, toggleChat, pane: view, selectPane: select } = useWorkspace()
  const [tree, show] = useState(window.innerWidth > 950)
  const [drawer, showDrawer] = useState(false)
  const [narrow, compact] = useState(window.innerWidth < 780)
  useEffect(() => {
    const onResize = () => compact(window.innerWidth < 780)
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [])
  useEffect(() => {
    if (narrow) {
      showDrawer(false)
      toggleChat(false)
    }
  }, [documentId, noteId, narrow, toggleChat, view])
  useEffect(() => {
    if (!narrow || (!drawer && !chatOpen)) return
    const close = (e: KeyboardEvent) => {
      if (
        e.key !== 'Escape' ||
        e.defaultPrevented ||
        document.querySelector('[role="dialog"],[role="menu"]')
      )
        return
      showDrawer(false)
      toggleChat(false)
    }
    window.addEventListener('keydown', close)
    return () => window.removeEventListener('keydown', close)
  }, [drawer, narrow, chatOpen, toggleChat])
  if (isPending) return <Loading />
  if (error) return <Problem error={error} retry={refetch} />
  const doc = data.documents.find((d) => d.id === documentId),
    note = noteId ? data.documents.find((d) => d.note_id === noteId) : undefined
  const reader = doc && (!narrow || !note || view === 'reading'),
    writing = note && noteId && (!narrow || !doc || view === 'note')
  const active = view === 'note' ? (note?.id ?? doc?.id) : (doc?.id ?? note?.id)
  return (
    <div className="workspace">
      <header className="workspace-head">
        <Button
          title="切换目录"
          size="icon"
          aria-pressed={narrow ? drawer : tree}
          variant={(narrow ? drawer : tree) ? 'soft' : 'ghost'}
          onClick={() => {
            if (narrow) {
              toggleChat(false)
              showDrawer(!drawer)
            } else show(!tree)
          }}
        >
          <PanelLeft />
        </Button>
        <strong>学习工作台</strong>
        {narrow && note && doc && (
          <Button
            variant="soft"
            size="sm"
            onClick={() => {
              showDrawer(false)
              toggleChat(false)
              select(view === 'note' ? 'reading' : 'note')
            }}
          >
            {view === 'note' ? '阅读' : '笔记'}
          </Button>
        )}
        <span className="flex-fill" />
        <NewNote mini={narrow} />
        <Button
          variant={chatOpen ? 'soft' : 'ghost'}
          size="sm"
          title="切换伴学助手"
          aria-pressed={chatOpen}
          onClick={() => {
            showDrawer(false)
            toggleChat(!chatOpen)
          }}
        >
          <PanelRight />
          {narrow && chatOpen ? '收起伴学' : 'AI 伴学'}
        </Button>
      </header>
      <div className="flex-fill work-panels">
        {narrow && (drawer || chatOpen) && (
          <div className="mobile-pane">
            {drawer ? (
              <Tree active={active} onGo={() => showDrawer(false)} />
            ) : (
              <Suspense fallback={<Loading />}>
                <ChatPanel />
              </Suspense>
            )}
          </div>
        )}
        <div className="desk-panels" inert={narrow && (drawer || chatOpen)}>
          <PanelGroup direction="horizontal" autoSaveId="zhi-reader-layout">
            {tree && !narrow && (
              <>
                <Panel id="library" order={1} defaultSize={19} minSize={14} maxSize={36}>
                  <Tree active={active} />
                </Panel>
                <PanelResizeHandle className="divider" />
              </>
            )}
            <Panel id="center" order={2} minSize={25}>
              <PanelGroup direction="horizontal" autoSaveId="zhi-split">
                {reader && (
                  <Panel id="document" order={1} minSize={30} defaultSize={55}>
                    <Suspense fallback={<Loading />}>
                      <Reader key={doc.id} doc={doc} />
                    </Suspense>
                  </Panel>
                )}
                {reader && writing && <PanelResizeHandle className="divider" />}
                {writing && (
                  <Panel id="note" order={2} minSize={28}>
                    <Suspense fallback={<Loading />}>
                      <NotePanel key={noteId} id={noteId} title={note.file_name.slice(0, -3)} />
                    </Suspense>
                  </Panel>
                )}
                {!reader && !writing && (
                  <Panel id="start" order={3}>
                    <div className="work-empty">
                      <Empty
                        icon={BookOpen}
                        title="打开一份资料，开始阅读"
                        hint="从左侧目录打开教材，或新建一篇笔记。两者都打开时，可以并排阅读和记录。"
                      >
                        <div className="row wrap">
                          <Button asChild>
                            <Link to="/library">
                              <LibraryBig />
                              浏览资料库
                            </Link>
                          </Button>
                          <NewNote />
                        </div>
                      </Empty>
                    </div>
                  </Panel>
                )}
              </PanelGroup>
            </Panel>
            {chatOpen && !narrow && (
              <>
                <PanelResizeHandle className="divider" />
                <Panel order={3} id="assistant" defaultSize={27} minSize={20} maxSize={48}>
                  <Suspense fallback={<Loading />}>
                    <ChatPanel />
                  </Suspense>
                </Panel>
              </>
            )}
          </PanelGroup>
        </div>
      </div>
    </div>
  )
}
