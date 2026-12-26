import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { toast } from 'sonner'
import { api, queries } from '@/api/client'
import { Button } from '@/components/ui/button'
import { Modal, Problem } from '@/components/ui/common'

export function MemoryDialog({ initial, close }: { initial: string; close: () => void }) {
  const [text, set] = useState(initial)
  const save = useMutation({
    mutationFn: async () => (await api.post<{ changed: boolean }>('/learning/memory', { text })).data,
    onSuccess: async (r) => {
      await queries.invalidateQueries({ queryKey: ['me'] })
      toast.success(r.changed ? '已保存到伴学记忆' : '这条偏好已经记住了')
      close()
    },
  })
  return (
    <Modal
      open
      onClose={() => {
        if (!save.isPending) close()
      }}
      title="记住学习偏好"
      description="保存后，其他伴学对话也能使用这条偏好。可以在个人设置中修改或清除。"
    >
      <form
        className="stack"
        onSubmit={(e) => {
          e.preventDefault()
          if (text.trim()) save.mutate()
        }}
      >
        <label className="field">
          希望助手记住什么？
          <textarea
            value={text}
            onChange={(e) => set(e.target.value)}
            required
            maxLength={1800}
            rows={5}
            autoFocus
            placeholder="例如初学编程时，希望用 Python 举例"
          />
          <small>{text.length} / 1800 字。仅保存学习习惯，请不要填写敏感信息。</small>
        </label>
        {save.error && <Problem error={save.error} />}
        <div className="actions">
          <Button variant="outline" type="button" onClick={close} disabled={save.isPending}>
            取消
          </Button>
          <Button type="submit" busy={save.isPending} disabled={!text.trim() || text.length > 1800}>
            确认记住
          </Button>
        </div>
      </form>
    </Modal>
  )
}
