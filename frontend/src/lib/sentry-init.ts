import * as Sentry from '@sentry/react'

export function initSentry(): void {
  const dsn = import.meta.env.VITE_SENTRY_DSN
  if (!dsn) {
    // eslint-disable-next-line no-console
    console.info('[sentry] disabled: VITE_SENTRY_DSN is empty')
    return
  }

  Sentry.init({
    dsn,
    environment: import.meta.env.MODE,
    // Errors only for the demo - no performance/tracing.
    tracesSampleRate: 0,
    // Loud while we are still tuning the demo: prints SDK lifecycle and
    // every send attempt to the console. Cheap insurance for spotting
    // ad-blockers swallowing the ingest request on stage.
    debug: true,
  })

  // eslint-disable-next-line no-console
  console.info('[sentry] initialised', { dsn, environment: import.meta.env.MODE })
}
