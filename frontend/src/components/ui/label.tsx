import { forwardRef, type LabelHTMLAttributes } from 'react'

import { cn } from '@/lib/cn'

export const Label = forwardRef<HTMLLabelElement, LabelHTMLAttributes<HTMLLabelElement>>(
  function Label({ className, ...props }, ref) {
    return (
      // biome-ignore lint/a11y/noLabelWithoutControl: thin wrapper; callers always pass htmlFor
      <label
        ref={ref}
        className={cn(
          'text-sm font-medium leading-none peer-disabled:cursor-not-allowed peer-disabled:opacity-70',
          className,
        )}
        {...props}
      />
    )
  },
)
