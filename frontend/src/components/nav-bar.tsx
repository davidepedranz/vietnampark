import { Link, useRouterState } from '@tanstack/react-router'

import { Button } from '@/components/ui/button'
import { isAdminSession, useAuth } from '@/lib/auth'
import { cn } from '@/lib/cn'

interface NavItem {
  path: '/' | '/me' | '/demo/simulate' | '/demo/settings'
  label: string
  admin?: boolean
}

const NAV: NavItem[] = [
  { path: '/', label: 'Stats' },
  { path: '/me', label: 'My Account' },
  { path: '/demo/simulate', label: 'Simulate', admin: true },
  { path: '/demo/settings', label: 'Demo Settings', admin: true },
]

export function NavBar() {
  const auth = useAuth()
  const isAdmin = isAdminSession(auth.session)
  const visible = NAV.filter((n) => !n.admin || isAdmin)
  const currentPath = useRouterState({ select: (s) => s.location.pathname })

  return (
    <header className="sticky top-0 z-10 border-b border-zinc-200 bg-white/80 backdrop-blur">
      <div className="mx-auto max-w-6xl flex items-center gap-6 px-6 h-14">
        <Link to="/" className="flex items-center gap-2 font-semibold tracking-tight">
          <span className="inline-block h-5 w-5 rounded-sm bg-emerald-600" />
          <span>VietnamPark</span>
        </Link>
        <nav className="flex items-center gap-1">
          {visible.map((r) => {
            const active = r.path === '/' ? currentPath === '/' : currentPath.startsWith(r.path)
            return (
              <Link
                key={r.path}
                to={r.path}
                className={cn(
                  'rounded-md px-3 py-1.5 text-sm transition-colors',
                  active
                    ? 'bg-emerald-50 text-emerald-700 font-medium'
                    : 'text-slate-600 hover:text-slate-900',
                )}
              >
                {r.label}
              </Link>
            )
          })}
        </nav>
        <div className="ml-auto flex items-center gap-3">
          {auth.session ? (
            <>
              {isAdmin ? (
                <span className="inline-flex h-5 items-center rounded-md border border-emerald-200 bg-emerald-50 px-1.5 text-[10px] font-medium uppercase tracking-wider text-emerald-700">
                  Admin
                </span>
              ) : null}
              <span className="text-xs text-zinc-500 font-mono">{auth.session.username}</span>
              <Button variant="outline" size="sm" onClick={auth.signOut}>
                Logout
              </Button>
            </>
          ) : (
            <Button size="sm" onClick={auth.openSignIn}>
              Sign in
            </Button>
          )}
        </div>
      </div>
    </header>
  )
}
