import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { useNavigate } from 'react-router'
import { FilePlus2 } from 'lucide-react'
import { createNote } from '@/api/notes'
import { Modal, Problem } from '@/components/ui/common'
import { Button } from '@/components/ui/button'
import { useFiles } from '@/components/folder-tree/LibraryProvider'
import { FolderSelect } from '@/components/folder-tree/EntryDialog'
export function NewNote({ mini = false }: { mini?: boolean }) {
  const [open, toggle] = useState(false)
  const { current } = useFiles()
  const [folder, set] = useState(current)
  const navigate = useNavigate()
  const add = useMutation({
    mutationFn: (title: string) => createNote(title, folder),
    onSuccess: () => {
      toggle(false)
      navigate('/workspace')
    },
  })
  return (
    <>
      <Button
        size={mini ? 'icon' : 'default'}
        variant={mini ? 'ghost' : 'outline'}
        title="新建笔记"
        onClick={() => {
          set(current)
          toggle(true)
          add.reset()
        }}
      >
        <FilePlus2 />
        {!mini && '新建笔记'}
      </Button>
      <Modal open={open} title="新建笔记" onClose={() => toggle(false)}>
        <form
          className="stack"
          onSubmit={(e) => {
            e.preventDefault()
            add.mutate(String(new FormData(e.currentTarget).get('title')))
          }}
        >
          <label className="field">
            笔记标题
            <input required autoFocus name="title" maxLength={252} placeholder="输入笔记标题" />
          </label>
          <label className="field">
            保存位置
            <FolderSelect value={folder} onChange={set} />
          </label>
          {add.isError && <Problem error={add.error} />}
          <div className="actions">
            <Button type="submit" busy={add.isPending}>
              创建笔记
            </Button>
          </div>
        </form>
      </Modal>
    </>
  )
}
