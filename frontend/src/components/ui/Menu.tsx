import * as Dropdown from '@radix-ui/react-dropdown-menu'
import type { ReactNode } from 'react'
import type { LucideIcon } from 'lucide-react'
import '@/styles/menu.css'

export function Menu({
  trigger,
  children,
  align = 'end',
}: {
  trigger: ReactNode
  children: ReactNode
  align?: 'start' | 'end'
}) {
  return (
    <Dropdown.Root>
      <Dropdown.Trigger asChild>{trigger}</Dropdown.Trigger>
      <Dropdown.Portal>
        <Dropdown.Content className="popup-menu" sideOffset={5} align={align} collisionPadding={8}>
          {children}
        </Dropdown.Content>
      </Dropdown.Portal>
    </Dropdown.Root>
  )
}
export function Action({
  icon: Icon,
  children,
  onSelect,
  danger,
  href,
}: {
  icon: LucideIcon
  children: ReactNode
  onSelect?: () => void
  danger?: boolean
  href?: string
}) {
  const label = (
    <>
      <Icon size={16} />
      {children}
    </>
  )
  return (
    <Dropdown.Item
      className={'menu-item' + (danger ? ' danger' : '')}
      onSelect={onSelect}
      asChild={!!href}
    >
      {href ? (
        <a href={href} download>
          {label}
        </a>
      ) : (
        label
      )}
    </Dropdown.Item>
  )
}
