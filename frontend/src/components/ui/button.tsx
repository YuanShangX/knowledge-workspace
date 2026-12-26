import { Slot } from '@radix-ui/react-slot'
import { cva, type VariantProps } from 'class-variance-authority'
import { LoaderCircle } from 'lucide-react'
import { forwardRef, type ButtonHTMLAttributes } from 'react'
import { cn } from '@/lib/utils'

const styles = cva('btn', {
  variants: {
    variant: {
      default: 'btn-primary',
      outline: 'btn-outline',
      ghost: 'btn-ghost',
      danger: 'btn-danger',
      soft: 'btn-soft',
    },
    size: { default: '', sm: 'btn-sm', icon: 'btn-icon', lg: 'btn-lg' },
  },
  defaultVariants: { variant: 'default', size: 'default' },
})
type Props = ButtonHTMLAttributes<HTMLButtonElement> &
  VariantProps<typeof styles> & { asChild?: boolean; busy?: boolean }
export const Button = forwardRef<HTMLButtonElement, Props>(
  ({ variant, size, busy, disabled, asChild, className, type = 'button', children, ...props }, ref) => {
    const Tag = asChild ? Slot : 'button'
    return (
      <Tag
        ref={ref}
        type={type}
        disabled={disabled || busy}
        aria-busy={busy || undefined}
        className={cn(styles({ variant, size }), className)}
        {...props}
      >
        {busy ? (
          <>
            <LoaderCircle className="spin" />
            {children}
          </>
        ) : (
          children
        )}
      </Tag>
    )
  },
)
Button.displayName = 'Button'
