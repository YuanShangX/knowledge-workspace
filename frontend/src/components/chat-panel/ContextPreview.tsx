import { X } from 'lucide-react'
import { useWorkspace } from '@/stores/workspace'
import { Button } from '@/components/ui/button'
export function ContextPreview() {
  const { context, ask } = useWorkspace()
  if (!context) return null
  return (
    <div className="context-preview">
      <div className="row between">
        <small className="truncate">
          {context.name}
          {context.page_no ? ' · 第 ' + context.page_no + ' 页' : ''}
        </small>
        <Button size="icon" variant="ghost" title="移除上下文" onClick={() => ask(null)}>
          <X />
        </Button>
      </div>
      {context.image ? <img src={context.image} alt="框选截图" /> : <p>{context.text}</p>}
    </div>
  )
}
