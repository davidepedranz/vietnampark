import { Button } from '@/components/ui/button'
import { useAuth } from '@/lib/auth'

export function MeEmpty() {
  const auth = useAuth()
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">My account</h1>
        <p className="mt-1 text-sm text-zinc-500">
          Manage your plate, reservations, and gate history.
        </p>
      </header>

      <div className="rounded-2xl border border-dashed border-zinc-300 bg-zinc-50/50 px-10 py-16">
        <div className="mx-auto flex max-w-[460px] flex-col items-center text-center">
          <div className="flex h-14 w-14 items-center justify-center rounded-full bg-white text-emerald-600 ring-1 ring-zinc-200">
            <svg
              viewBox="0 0 20 20"
              className="h-6 w-6"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.6"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <circle cx="10" cy="7" r="3" />
              <path d="M3.5 17a6.5 6.5 0 0113 0" />
            </svg>
          </div>
          <div className="mt-5 text-2xl font-semibold tracking-tight">
            You&apos;re not signed in
          </div>
          <div className="mt-2 max-w-[360px] text-sm text-slate-500">
            Sign in to register your plate, reserve a date, and review your gate history.
          </div>
          <div className="mt-7">
            <Button size="lg" onClick={auth.openSignIn}>
              Sign in
            </Button>
          </div>
          <div className="mt-8 text-xs text-slate-400">
            No account? You can still park as a walk-up.
          </div>
        </div>
      </div>
    </div>
  )
}
