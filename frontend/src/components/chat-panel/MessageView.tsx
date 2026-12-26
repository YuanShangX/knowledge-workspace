import { ToolResult } from './ToolResult'
import { useState } from 'react'
import { MemoryDialog } from '@/components/learning/MemoryDialog'
import { BookmarkPlus, Clipboard, NotebookPen, FilePlus2 } from 'lucide-react'
import { toast } from 'sonner'
import { type Message, type Trace } from '@/api/chat'
import { showError } from '@/api/client'
import { appendMarkdown } from '@/api/notes'
import { Button } from '@/components/ui/button'
import { CitationCard } from '@/components/folder-tree/Search'
import { useFiles } from '@/components/folder-tree/LibraryProvider'
import Markdown from '@/components/ui/Markdown'
const tools: Record<string, string> = {
  search_knowledge: '检索资料',
  read_document: '阅读原文',
  list_notes: '列出笔记',
  read_note: '读取笔记',
  create_note: '创建笔记',
  update_note: '追加笔记',
  generate_review: '整理复习资料',
  get_knowledge_state: '查看学习状态',
  update_knowledge_state: '记录知识点复习',
  generate_questions: '生成题目',
  save_questions: '保存题目',
  list_wrong_questions: '查询错题',
  summarize_wrong_questions: '归纳错题',
  grade_homework: '独立批改',
  save_grading_to_wrong_book: '导入作业错题',
  create_study_plan: '生成学习计划',
  create_task: '创建待办',
  list_tasks: '查看待办',
  complete_task: '完成待办',
  start_focus_timer: '开始专注',
  get_study_record: '查看学习统计',
  get_exam_info: '查询考试日程',
  get_school_info: '查询院校专业',
}
export function ToolTrace({ items }: { items: Trace[] }) {
  return items.length ? (
    <div className="tool-trace">
      {items.map((t, i) => (
        <small key={i}>
          {tools[t.name] || t.name} · {{ running: '执行中', done: '完成', error: '失败' }[t.status]}
          {t.link && t.status === 'done' && <ToolResult item={t.link} />}
        </small>
      ))}
    </div>
  ) : null
}
export function MessageView({
  message: m,
  streaming = false,
}: {
  message: Message
  streaming?: boolean
}) {
  const { current } = useFiles()
  const [remember, openMemory] = useState(false)
  function insert(fresh: boolean) {
    appendMarkdown(m.content, current, fresh, '伴学笔记')
      .then(() => toast.success('已写入笔记'))
      .catch(showError)
  }
  if (m.role === 'user')
    return (
      <div className="question-bubble">
        {m.image_url && <img src={m.image_url} alt="提问截图" />}
        <p>{m.content}</p>
        {m.id > 0 && (
          <Button title="记住学习偏好" size="icon" variant="ghost" onClick={() => openMemory(true)}>
            <BookmarkPlus />
          </Button>
        )}
        {remember && (
          <MemoryDialog initial={m.content.split('\n\n> ')[0]} close={() => openMemory(false)} />
        )}
      </div>
    )
  return (
    <article className="answer">
      <small className="answer-tag">知屿 · {m.mode === 'general' ? '通用' : '资料'}</small>
      <ToolTrace items={m.tool_calls} />
      <Markdown text={m.content} />
      {m.citations.length > 0 && (
        <details open>
          <summary>参考资料 · {m.citations.length}</summary>
          {m.citations.map((item, i) => (
            <CitationCard key={i} item={item} compact />
          ))}
        </details>
      )}
      {!streaming && (
        <div className="row wrap">
          <Button size="sm" variant="ghost" onClick={() => insert(false)}>
            <NotebookPen />
            写入笔记
          </Button>
          <Button size="icon" title="另存为新笔记" variant="ghost" onClick={() => insert(true)}>
            <FilePlus2 />
          </Button>
          <Button
            size="icon"
            title="复制回答"
            variant="ghost"
            onClick={() =>
              navigator.clipboard
                .writeText(m.content)
                .then(() => toast.success('已复制'))
                .catch(showError)
            }
          >
            <Clipboard />
          </Button>
        </div>
      )}
    </article>
  )
}
