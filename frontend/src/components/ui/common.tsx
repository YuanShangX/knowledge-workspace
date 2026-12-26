import * as Dialog from '@radix-ui/react-dialog'
import { AlertCircle, Eye, EyeOff, LoaderCircle, X, type LucideIcon } from 'lucide-react'
import { useState, type ReactNode, type InputHTMLAttributes } from 'react'
import { errorText } from '@/api/client'
import { Button } from './button'

export function Brand() {
  return (
    <div className="brand">
      <img src="/mark.svg" alt="" />
      <strong>知屿</strong>
      <span>学习工作台</span>
    </div>
  )
}
export function Loading({ label = '正在载入' }: { label?: string }) {
  return (
    <div role="status" className="status-line">
      <LoaderCircle size={19} className="spin" />
      {label}
    </div>
  )
}
export function Problem({ error, retry }: { error: unknown; retry?: () => void }) {
  return (
    <div role="alert" className="problem">
      <AlertCircle size={16} />
      {errorText(error)}
      {retry && (
        <Button variant="outline" size="sm" onClick={retry}>
          重试
        </Button>
      )}
    </div>
  )
}
export function Empty({
  icon: Icon,
  title,
  hint,
  children,
}: {
  icon: LucideIcon
  title: string
  hint?: string
  children?: ReactNode
}) {
  return (
    <div className="empty">
      <div className="empty-icon">
        <Icon size={27} />
      </div>
      <h3>{title}</h3>
      {hint && <p>{hint}</p>}
      {children}
    </div>
  )
}
export function Modal({
  title,
  description,
  open,
  onClose,
  children,
  wide = false,
}: {
  title: string
  description?: string
  open: boolean
  onClose: () => void
  children: ReactNode
  wide?: boolean
}) {
  return (
    <Dialog.Root
      open={open}
      onOpenChange={(v) => {
        if (!v) onClose()
      }}
    >
      <Dialog.Portal>
        <Dialog.Overlay className="veil" />
        <Dialog.Content className={'dialog' + (wide ? ' wide' : '')} aria-describedby={undefined}>
          <header className="row between">
            <Dialog.Title>{title}</Dialog.Title>
            <Dialog.Close asChild>
              <Button variant="ghost" size="icon" aria-label="关闭">
                <X />
              </Button>
            </Dialog.Close>
          </header>
          {description && <Dialog.Description>{description}</Dialog.Description>}
          {children}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
export function PasswordField({
  label,
  ...props
}: InputHTMLAttributes<HTMLInputElement> & { label: string }) {
  const [visible, toggle] = useState(false)
  return (
    <label className="field">
      {label}
      <span className="password">
        <input required minLength={8} maxLength={72} type={visible ? 'text' : 'password'} {...props} />
        <button
          type="button"
          onClick={() => toggle(!visible)}
          aria-label={visible ? '隐藏密码' : '显示密码'}
        >
          {visible ? <EyeOff size={17} /> : <Eye size={17} />}
        </button>
      </span>
    </label>
  )
}
