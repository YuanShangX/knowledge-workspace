import { Link } from 'react-router'
import { ArrowUpRight } from 'lucide-react'
import { type ToolLink } from '@/api/chat'
import { showError } from '@/api/client'
import { fetchNote, openNote } from '@/api/notes'
import { useFiles } from '@/components/folder-tree/LibraryProvider'

const paths: Record<string, [string, string]> = {
  knowledge: ['/knowledge', '知识图谱'],
  focus: ['/planning', '计划与专注'],
  wrong: ['/practice?tab=wrong', '错题本'],
  exams: ['/exams', '考试日程'],
  schools: ['/exams?tab=schools', '考研院校'],
  tasks: ['/planning', '待办列表'],
}
function target(item: ToolLink): [string, string] | undefined {
  const key = item.id
  if (key && Number.isSafeInteger(key) && key > 0) {
    if (item.kind === 'paper') return ['/practice?paper=' + key, '打开试卷']
    if (item.kind === 'question')
      return [
        '/practice?question=' +
          key +
          '&next=' +
          (item.remaining || []).filter(Number.isSafeInteger).join(','),
        '开始练习',
      ]
    if (item.kind === 'task') return ['/planning?day=' + encodeURIComponent(item.date || ''), '查看待办']
    if (item.kind === 'plan') return ['/planning?plan=' + key, '查看计划']
    if (item.kind === 'grading') return ['/grading?id=' + key, '打开批改报告']
  }
  return paths[item.kind]
}
export function ToolResult({ item }: { item: ToolLink }) {
  const { go } = useFiles()
  if (item.kind === 'note' && item.id) {
    const id = item.id
    return (
      <button
        className="tool-result"
        onClick={() =>
          fetchNote(id)
            .then((note) => {
              openNote(note)
              go(note.folder_id)
            })
            .catch(showError)
        }
      >
        打开笔记
        <ArrowUpRight size={12} />
      </button>
    )
  }
  const link = target(item)
  return link ? (
    <Link to={link[0]} className="tool-result">
      {link[1]}
      <ArrowUpRight size={12} />
    </Link>
  ) : null
}
