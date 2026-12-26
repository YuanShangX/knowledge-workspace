import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { ArrowUp, History, MessageSquarePlus, Pencil, Sparkles, Square } from 'lucide-react'
import { api, get, showError } from '@/api/client'
import { type Chat, type Message } from '@/api/chat'
import { isReady, scopeUnavailable, useLibrary } from '@/api/library'
import { useChat } from '@/stores/chat'
import { useWorkspace } from '@/stores/workspace'
import { Button } from '@/components/ui/button'
import { Empty, Loading, Modal, Problem } from '@/components/ui/common'
import { sendQuestion, stopAnswer, useConversation } from '@/stores/conversation'
import { ScopeSelect } from '@/components/folder-tree/Search'
import { ContextPreview } from './ContextPreview'
import { MessageView, ToolTrace } from './MessageView'
import { dateTime } from '@/lib/utils'
import '@/styles/chat.css'

export default function ChatPanel() {
  const { id, mode, scope, select, setMode, setScope } = useChat()
  const { context, ask, documentId, noteId } = useWorkspace()
  const library = useLibrary()
  const currentSource =
    documentId ?? library.data?.documents.find((d) => noteId && d.note_id === noteId)?.id
  const [show, history] = useState(false),
    [name, rename] = useState<Chat | null>(null)
  const { text, input, pending, reply, error, status, completed, reset } = useConversation()
  const invalidScope = mode === 'rag' && scopeUnavailable(library.data, scope)
  const bottom = useRef<HTMLDivElement>(null)
  const chats = useQuery({
    queryKey: ['chats'],
    queryFn: () => get<Chat[]>('/chats'),
    refetchOnWindowFocus: 'always',
  })
  const messages = useQuery({
    queryKey: ['messages', id],
    queryFn: () => get<Message[]>('/chats/' + id + '/messages'),
    enabled: !!id,
  })
  const current = chats.data?.find((c) => c.id === id)
  const busy = !!pending
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: 'nearest' })
  }, [pending, reply?.content, messages.data, error, completed])
  function change(chat: Chat | null) {
    reset()
    select(chat)
    history(false)
    ask(null)
  }
  return (
    <aside className="chat-pane">
      <header className="pane-title">
        <Sparkles size={16} />
        <strong className="truncate">{current?.title || 'AI 伴学'}</strong>
        <Button
          variant="ghost"
          size="icon"
          title="历史会话"
          disabled={busy}
          onClick={() => history(true)}
        >
          <History />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          title="新建对话"
          disabled={busy}
          onClick={() => change(null)}
        >
          <MessageSquarePlus />
        </Button>
      </header>
      <div className="chat-options">
        <div className="segments">
          {(['rag', 'general'] as const).map((m) => (
            <button key={m} disabled={busy} aria-pressed={m === mode} onClick={() => setMode(m)}>
              {m === 'rag' ? '资料模式' : '通用 AI'}
            </button>
          ))}
        </div>
        {mode === 'rag' && !busy && (
          <div className="row">
            <ScopeSelect value={scope} onChange={setScope} />
            {currentSource &&
              library.data?.documents.some((d) => d.id === currentSource && isReady(d)) && (
                <Button size="sm" variant="ghost" onClick={() => setScope('d' + currentSource)}>
                  {documentId ? '当前文档' : '当前笔记'}
                </Button>
              )}
          </div>
        )}
      </div>
      <div className="chat-feed scroll flex-fill">
        {messages.isError ? (
          <Problem error={messages.error} retry={messages.refetch} />
        ) : id && messages.isPending ? (
          <Loading />
        ) : null}
        {!messages.data?.length && !busy && !messages.isLoading && (
          <Empty
            icon={Sparkles}
            title="这次想学什么？"
            hint={
              mode === 'rag'
                ? '我会查找已索引的资料，结合原文和你当前阅读的页面回答。'
                : '直接提问、选中文字或框选截图。此模式不会检索资料库。'
            }
          />
        )}
        {messages.data?.map((m) => (
          <MessageView key={m.id} message={m} />
        ))}
        {pending && <MessageView message={pending} />}
        {reply && <MessageView message={reply} streaming />}
        {status && <Loading label={status} />}
        {!!error && <Problem error={error} />}
        {completed.length > 0 && (
          <div role="status">
            <small>本轮有操作已完成，请先核对结果，避免重复提交。</small>
            <ToolTrace items={completed} />
          </div>
        )}
        <div ref={bottom} />
      </div>
      <div className="composer">
        {!busy && invalidScope && (
          <p role="alert" className="danger">
            原检索范围已不可用，请重新选择资料。
          </p>
        )}
        {!busy && <ContextPreview />}
        <textarea
          aria-label="向伴学助手提问"
          placeholder={context ? '想了解这部分的什么？' : '输入问题，按 Enter 发送'}
          value={text}
          disabled={busy}
          maxLength={12000}
          onChange={(e) => input(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault()
              void sendQuestion()
            }
          }}
        />
        <div className="row between">
          <small>Shift + Enter 换行</small>
          {busy ? (
            <Button title="停止回答" size="icon" onClick={stopAnswer}>
              <Square />
            </Button>
          ) : (
            <Button
              size="icon"
              title="发送问题"
              disabled={!text.trim() || invalidScope}
              onClick={sendQuestion}
            >
              <ArrowUp />
            </Button>
          )}
        </div>
      </div>
      <Modal open={show} title="历史会话" onClose={() => history(false)}>
        {chats.isPending ? (
          <Loading label="正在读取会话" />
        ) : chats.isError ? (
          <Problem error={chats.error} retry={chats.refetch} />
        ) : chats.data?.length ? (
          chats.data.map((c) => (
            <div className="row" key={c.id}>
              <button className="history-item flex-fill" onClick={() => change(c)}>
                <strong className="truncate">{c.title}</strong>
                <small>{dateTime(c.updated_at)}</small>
              </button>
              <Button variant="ghost" title="重命名会话" size="icon" onClick={() => rename(c)}>
                <Pencil />
              </Button>
            </div>
          ))
        ) : (
          <p>还没有保存的会话。</p>
        )}
      </Modal>
      {name && (
        <Modal open title="重命名会话" onClose={() => rename(null)}>
          <form
            className="stack"
            onSubmit={(e) => {
              e.preventDefault()
              api
                .patch('/chats/' + name.id, { title: new FormData(e.currentTarget).get('title') })
                .then(() => {
                  rename(null)
                  void chats.refetch()
                })
                .catch(showError)
            }}
          >
            <input
              name="title"
              aria-label="会话名称"
              autoFocus
              defaultValue={name.title}
              required
              maxLength={255}
            />
            <Button type="submit">保存名称</Button>
          </form>
        </Modal>
      )}
    </aside>
  )
}
