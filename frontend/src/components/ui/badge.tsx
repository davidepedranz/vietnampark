import type { HTMLAttributes } from 'react'

import { cn } from '@/lib/cn'

export type BadgeVariant =
  | 'default'
  | 'secondary'
  | 'outline'
  | 'success'
  | 'warning'
  | 'destructive'
  | 'info'
  | 'none'

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
  default: 'border-transparent bg-emerald-600 text-white',
  secondary: 'border-transparent bg-slate-100 text-slate-700',
  outline: 'border-slate-200 text-slate-700',
  success: 'border-transparent bg-emerald-100 text-emerald-800',
  warning: 'border-transparent bg-amber-100 text-amber-900',
  destructive: 'border-transparent bg-red-100 text-red-800',
  info: 'border-transparent bg-emerald-100 text-emerald-800',
  none: '',
}

interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant
}

export function Badge({ className, variant = 'default', ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium transition-colors',
        VARIANT_CLASSES[variant],
        className,
      )}
      {...props}
    />
  )
}
