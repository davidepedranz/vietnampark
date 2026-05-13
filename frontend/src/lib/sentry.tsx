import * as Sentry from '@sentry/react'

export const SentryErrorBoundary = Sentry.ErrorBoundary

export function CrashFallback() {
  return (
    <div className="mx-auto max-w-xl px-6 py-16 text-sm text-zinc-700">
      <h1 className="mb-2 text-lg font-semibold text-zinc-900">Something broke.</h1>
      <p>The error has been captured. Reload the page to continue.</p>
    </div>
  )
}
