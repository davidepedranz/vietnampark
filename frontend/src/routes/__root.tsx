import type { QueryClient } from '@tanstack/react-query'
import { createRootRouteWithContext, Outlet, useRouterState } from '@tanstack/react-router'
import { TanStackRouterDevtools } from '@tanstack/react-router-devtools'
import { useEffect, useRef } from 'react'

import { NavBar } from '@/components/nav-bar'
import { SignInOverlay } from '@/components/sign-in-overlay'
import { trackClientEvent } from '@/lib/analytics'
import { useAuth } from '@/lib/auth'

interface RouterContext {
  queryClient: QueryClient
}

export const Route = createRootRouteWithContext<RouterContext>()({
  component: RootLayout,
})

function RootLayout() {
  const auth = useAuth()
  usePageViewTracking()
  return (
    <div className="min-h-full">
      <NavBar />
      <main className="mx-auto max-w-6xl px-6 py-10">
        <Outlet />
      </main>
      <SignInOverlay open={auth.signInOpen} onClose={auth.closeSignIn} />
      {import.meta.env.DEV ? <TanStackRouterDevtools position="bottom-right" /> : null}
    </div>
  )
}

function usePageViewTracking(): void {
  const pathname = useRouterState({ select: (s) => s.location.pathname })
  const previous = useRef<string | null>(null)
  useEffect(() => {
    if (previous.current === pathname) return
    trackClientEvent({
      type: 'page_view',
      path: pathname,
      referrer: previous.current ?? document.referrer ?? undefined,
    })
    previous.current = pathname
  }, [pathname])
}
