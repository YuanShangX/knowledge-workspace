import {
  CloudUpload,
  Download,
  Ellipsis,
  FileText,
  Folder,
  FolderInput,
  FolderPlus,
  FolderUp,
  Info,
  NotebookPen,
  Pencil,
  RefreshCcw,
  Search,
  SearchX,
  Trash2,
} from 'lucide-react'
import { changeIndex, downloadURL, type Entry, entryName, type FolderID } from '@/api/library'
import { showError } from '@/api/client'
import { Button } from '@/components/ui/button'
import { Action, Menu } from '@/components/ui/Menu'
import { useFiles } from './LibraryProvider'
export function FileIcon({ entry: e }: { entry: Entry }) {
  return 'name' in e ? (
    <Folder className="folder-icon" size={18} />
  ) : e.note_id ? (
    <NotebookPen className="note-icon" size={17} />
  ) : (
    <FileText className={'file-icon ' + e.file_type} size={17} />
  )
}
export function UploadButton({ folder, mini = false }: { folder: FolderID; mini?: boolean }) {
  const { select } = useFiles()
  return (
    <Menu
      trigger={
        <Button title="上传资料" variant={mini ? 'ghost' : 'default'} size={mini ? 'icon' : 'default'}>
          <CloudUpload />
          {!mini && '上传资料'}
        </Button>
      }
    >
      <Action icon={CloudUpload} onSelect={() => select(false, folder)}>
        上传文件
      </Action>
      <Action icon={FolderUp} onSelect={() => select(true, folder)}>
        上传文件夹
      </Action>
    </Menu>
  )
}
export function EntryMenu({ entry: e }: { entry: Entry }) {
  const { act, select } = useFiles()
  return (
    <Menu
      trigger={
        <Button className="entry-more" size="icon" variant="ghost" title={'管理 ' + entryName(e)}>
          <Ellipsis />
        </Button>
      }
    >
      {'name' in e ? (
        <>
          <Action icon={FolderPlus} onSelect={() => act({ kind: 'create', folder: e.id })}>
            新建子文件夹
          </Action>
          <Action icon={CloudUpload} onSelect={() => select(false, e.id)}>
            上传到此处
          </Action>
        </>
      ) : (
        <>
          <Action icon={Info} onSelect={() => act({ kind: 'info', entry: e })}>
            文件信息
          </Action>
          <Action icon={Download} href={downloadURL(e)}>
            下载文件
          </Action>
          <Action
            icon={e.is_indexed ? SearchX : Search}
            onSelect={() => {
              void changeIndex(e).catch(showError)
            }}
          >
            {e.is_indexed ? '移出 AI 检索' : '加入 AI 检索'}
          </Action>
          {e.parse_status === 'failed' && (
            <Action
              icon={RefreshCcw}
              onSelect={() => {
                void changeIndex(e, true).catch(showError)
              }}
            >
              重新解析
            </Action>
          )}
        </>
      )}
      <Action icon={Pencil} onSelect={() => act({ kind: 'rename', entry: e })}>
        重命名
      </Action>
      <Action icon={FolderInput} onSelect={() => act({ kind: 'move', entry: e })}>
        移动到
      </Action>
      <Action icon={Trash2} danger onSelect={() => act({ kind: 'delete', entry: e })}>
        删除
      </Action>
    </Menu>
  )
}
