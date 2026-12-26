import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { FileInput, FileText } from 'lucide-react'
import { toast } from 'sonner'
import { folderPaths, useLibrary } from '@/api/library'
import { fetchNote, useNotes } from '@/api/notes'
import { useWorkspace } from '@/stores/workspace'
import { Button } from '@/components/ui/button'
import { Empty, Loading, Modal, Problem } from '@/components/ui/common'

const kinds = [
  ['', '全部笔记'],
  ['review_summary', '复习总结'],
  ['wrong_summary', '错题归纳'],
] as const

type Props = { id: number; append: (text: string) => void; disabled: boolean }

export function InsertNote(props: Props) {
  const [open, toggle] = useState(false)
  return (
    <>
      <Button
        variant="ghost"
        size="icon"
        title="插入笔记内容"
        disabled={props.disabled}
        onClick={() => toggle(true)}
      >
        <FileInput />
      </Button>
      {open && <ChooseNote {...props} close={() => toggle(false)} />}
    </>
  )
}

function ChooseNote({ id, append, close }: Props & { close: () => void }) {
  const [query, search] = useState('')
  const [kind, filter] = useState('')
  const { data: library } = useLibrary()
  const paths = folderPaths(library?.folders ?? [])
  const notes = useNotes()
  const insert = useMutation({
    mutationFn: async (key: number) => {
      const source = await fetchNote(key)
      if (!source.content_md.trim()) throw Error('这篇笔记目前没有正文')
      if (useWorkspace.getState().noteId !== id) throw Error('当前笔记已切换，请重新选择')
      if (source.id === id) throw Error('不能把当前笔记插入自身')
      return source
    },
    onSuccess: (source) => {
      append('## ' + source.title + '\n\n' + source.content_md)
      close()
      toast.success('已追加到当前笔记末尾')
    },
  })
  const results = notes.data?.filter(
    (n) =>
      n.id !== id &&
      (!kind || n.note_type === kind) &&
      n.title.toLowerCase().includes(query.trim().toLowerCase()),
  )
  return (
    <Modal
      open
      title="插入笔记内容"
      description="选择一篇笔记，将已保存的标题和正文追加到当前笔记末尾。原笔记保持不变。"
      onClose={() => {
        if (!insert.isPending) close()
      }}
    >
      <div className="stack">
        <div className="segments">
          {kinds.map(([key, label]) => (
            <button
              key={key}
              disabled={insert.isPending}
              aria-pressed={key === kind}
              onClick={() => {
                filter(key)
                insert.reset()
              }}
            >
              {label}
            </button>
          ))}
        </div>
        <input
          autoFocus
          disabled={insert.isPending}
          type="search"
          aria-label="搜索笔记标题"
          placeholder="搜索笔记标题"
          value={query}
          onChange={(e) => {
            search(e.target.value)
            insert.reset()
          }}
        />
        {notes.isPending ? (
          <Loading />
        ) : notes.isError ? (
          <Problem error={notes.error} retry={notes.refetch} />
        ) : results?.length ? (
          <div className="insert-options scroll">
            {results.map((n) => (
              <button
                className="row item-link"
                key={n.id}
                onClick={() => insert.mutate(n.id)}
                disabled={insert.isPending}
              >
                <FileText size={17} />
                <span className="flex-fill">
                  {n.title}
                  <small>
                    {n.folder_id
                      ? paths
                          .get(n.folder_id)
                          ?.map((f) => f.name)
                          .join(' / ')
                      : '根目录'}
                  </small>
                </span>
                <small>{kinds.find(([key]) => key === n.note_type)?.[1] ?? '笔记'}</small>
              </button>
            ))}
          </div>
        ) : (
          <Empty icon={FileText} title="没有符合条件的其他笔记" hint="换个关键词或选择其他分类。" />
        )}
        {insert.isError && <Problem error={insert.error} />}
        {insert.isPending && <Loading label="正在读取笔记" />}
      </div>
    </Modal>
  )
}
