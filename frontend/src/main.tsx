import * as Sentry from '@sentry/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ReactQueryDevtools } from '@tanstack/react-query-devtools'
import { createRouter, RouterProvider } from '@tanstack/react-router'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import { trackClientEvent } from './lib/analytics'
import { AuthProvider } from './lib/auth-provider'
import { CrashFallback, SentryErrorBoundary } from './lib/sentry'
import { initSentry } from './lib/sentry-init'
import { routeTree } from './routeTree.gen'

import './index.css'

initSentry()

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 5_000,
      refetchOnWindowFocus: false,
      retry: 1,
    },
  },
})

const router = createRouter({
  routeTree,
  context: { queryClient },
  defaultPreload: 'intent',
})

declare module '@tanstack/react-router' {
  interface Register {
    router: typeof router
  }
}

const rootEl = document.getElementById('root')
if (!rootEl) throw new Error('#root element not found')

// React 19 routes errors through three new root callbacks. Sentry's
// `reactErrorHandler` wraps each one so uncaught, caught (via error
// boundary), and recoverable errors all reach the SDK - without this,
// errors that React handles internally never make it to Sentry.
createRoot(rootEl, {
  onUncaughtError: Sentry.reactErrorHandler(),
  onCaughtError: Sentry.reactErrorHandler(),
  onRecoverableError: Sentry.reactErrorHandler(),
}).render(
  <StrictMode>
    <SentryErrorBoundary
      fallback={<CrashFallback />}
      onError={(error) => {
        trackClientEvent({
          type: 'error',
          message: error instanceof Error ? error.message : String(error),
          stack: error instanceof Error ? error.stack : undefined,
          url: window.location.href,
        })
      }}
    >
      <QueryClientProvider client={queryClient}>
        <AuthProvider queryClient={queryClient}>
          <RouterProvider router={router} />
        </AuthProvider>
        <ReactQueryDevtools initialIsOpen={false} buttonPosition="bottom-left" />
      </QueryClientProvider>
    </SentryErrorBoundary>
  </StrictMode>,
)
