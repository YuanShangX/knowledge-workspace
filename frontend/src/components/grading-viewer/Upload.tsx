import { useRef, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { FileUp, Trash2 } from 'lucide-react'
import { api } from '@/api/client'
import { refreshGrading, type Job } from '@/api/grading'
import { Button } from '@/components/ui/button'
import { Modal, Problem } from '@/components/ui/common'

export function UploadHomework({ close, open }: { close: () => void; open: (id: number) => void }) {
  const [files, set] = useState<File[]>([]),
    [title, name] = useState(''),
    [progress, update] = useState(0)
  const input = useRef<HTMLInputElement>(null)
  function add(list: FileList) {
    const more = Array.from(list)
    if (!more.length) return
    set([...files, ...more])
    if (!title) name(more[0].name.replace(/\.[^.]+$/, ''))
  }
  const upload = useMutation({
    mutationFn: async (form: FormData) => {
      for (const file of files) form.append('files', file)
      return (
        await api.post<Job>('/grading', form, {
          timeout: 300000,
          onUploadProgress: (e) => update(Math.round((e.progress ?? 0) * 100)),
        })
      ).data
    },
    onSuccess: (job) => {
      void refreshGrading()
      close()
      open(job.id)
    },
  })
  return (
    <Modal
      title="提交作业"
      description="支持 JPG、PNG 和多页 PDF。页面将发送给配置的视觉模型独立批改。"
      open
      onClose={() => {
        if (!upload.isPending) close()
      }}
    >
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault()
          upload.mutate(new FormData(e.currentTarget))
        }}
      >
        <label className="field">
          作业标题
          <input
            name="title"
            value={title}
            onChange={(e) => name(e.target.value)}
            required
            maxLength={255}
          />
        </label>
        <label className="field">
          学科（选填）
          <input name="subject" maxLength={128} placeholder="便于匹配知识点" />
        </label>
        <input
          hidden
          data-testid="homework"
          type="file"
          multiple
          ref={input}
          accept=".jpg,.jpeg,.png,.pdf"
          onChange={(e) => {
            if (e.target.files) add(e.target.files)
            e.target.value = ''
          }}
        />
        <button
          type="button"
          className="homework-drop"
          disabled={upload.isPending}
          onClick={() => input.current?.click()}
          onDragOver={(e) => e.preventDefault()}
          onDrop={(e) => {
            e.preventDefault()
            add(e.dataTransfer.files)
          }}
        >
          <FileUp size={23} />
          点击选择或拖入作业文件
        </button>
        {!!files.length && (
          <div className="picker">
            {files.map((f, i) => (
              <div key={i} className="row">
                <span className="truncate flex-fill">
                  {i + 1}. {f.name}
                </span>
                <Button
                  size="icon"
                  variant="ghost"
                  title="移除"
                  disabled={upload.isPending}
                  onClick={() => set(files.filter((_, idx) => i !== idx))}
                >
                  <Trash2 />
                </Button>
              </div>
            ))}
          </div>
        )}
        {upload.isError && <Problem error={upload.error} />}
        <Button type="submit" disabled={!files.length || !title.trim()} busy={upload.isPending}>
          {upload.isPending ? '上传中 ' + progress + '%' : '开始批改'}
        </Button>
      </form>
    </Modal>
  )
}
