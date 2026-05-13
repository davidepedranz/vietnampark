import { ApiError } from '@/lib/api'

export function formatError(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.detail && typeof err.detail === 'object' && 'detail' in err.detail) {
      return String((err.detail as { detail?: unknown }).detail)
    }
    return err.message
  }
  if (err instanceof Error) return err.message
  return 'Request failed'
}
