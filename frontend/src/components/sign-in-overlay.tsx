import { useMutation } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { ApiError, api } from '@/lib/api'
import { useAuth } from '@/lib/auth'

interface SignInOverlayProps {
  open: boolean
  onClose: () => void
}

const TEST_USERS = [
  { u: 'mario.rossi', note: 'registered student / inside' },
  { u: 'giulia.bianchi', note: 'registered student / inside' },
  { u: 'luca.conti', note: 'registered student / outside' },
  { u: 'paolo.verdi', note: 'registered student / outside' },
  { u: 'admin', note: 'admin / simulate + admin tools' },
]

export function SignInOverlay({ open, onClose }: SignInOverlayProps) {
  const auth = useAuth()
  const [username, setUsername] = useState('')
  const [error, setError] = useState<string | null>(null)

  const login = useMutation({
    mutationFn: (u: string) => api.login(u),
    onSuccess: (res, u) => {
      auth.signIn({ token: res.token, username: u, expiresAt: res.expires_at })
      setUsername('')
      setError(null)
      onClose()
    },
    onError: (err) => {
      if (err instanceof ApiError) {
        setError(typeof err.detail === 'string' ? err.detail : err.message)
      } else {
        setError('Sign in failed')
      }
    },
  })

  useEffect(() => {
    if (open) return
    setUsername('')
    setError(null)
  }, [open])

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])

  if (!open) return null

  const submit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmed = username.trim()
    if (!trimmed) return
    login.mutate(trimmed)
  }

  return (
    <div className="fixed inset-0 z-50">
      <button
        type="button"
        aria-label="Close"
        onClick={onClose}
        className="absolute inset-0 bg-white/40 backdrop-blur-md"
      />
      <div className="relative flex h-full w-full items-start justify-center pt-28 px-6">
        <div className="w-full max-w-100 rounded-xl border border-white/60 bg-white/95 p-6 shadow-2xl ring-1 ring-black/5">
          <div className="flex items-start justify-between">
            <div className="flex h-9 w-9 items-center justify-center rounded-full bg-emerald-50 text-emerald-600">
              <svg
                viewBox="0 0 20 20"
                className="h-4 w-4"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <rect x="4" y="9" width="12" height="8" rx="1.5" />
                <path d="M7 9V6a3 3 0 016 0v3" />
              </svg>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              aria-label="Close"
            >
              <svg
                viewBox="0 0 20 20"
                className="h-4 w-4"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                aria-hidden="true"
              >
                <path d="M5 5l10 10M15 5L5 15" />
              </svg>
            </button>
          </div>
          <div className="mt-3 text-base font-semibold tracking-tight">Sign in</div>
          <div className="mt-0.5 text-xs text-slate-500">
            Username only. Sessions expire after 10 minutes.
          </div>
          <form onSubmit={submit} className="mt-5 space-y-3">
            <div className="space-y-2">
              <Label htmlFor="username">Username</Label>
              <Input
                id="username"
                value={username}
                onChange={(e) => setUsername(e.currentTarget.value)}
                placeholder="mario.rossi"
                autoFocus
                autoComplete="off"
              />
            </div>
            {error ? <p className="text-xs text-red-600">{error}</p> : null}
            <Button type="submit" className="w-full" disabled={login.isPending}>
              {login.isPending ? 'Signing in...' : 'Continue'}
            </Button>
          </form>

          <div className="mt-5 border-t border-zinc-100 pt-4">
            <div className="flex items-center justify-between">
              <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">
                Test users
              </div>
              <span className="font-mono text-[10px] text-zinc-400">demo only</span>
            </div>
            <div className="mt-2 grid grid-cols-1 gap-1.5">
              {TEST_USERS.map((t) => (
                <button
                  key={t.u}
                  type="button"
                  disabled={login.isPending}
                  onClick={() => {
                    setUsername(t.u)
                    login.mutate(t.u)
                  }}
                  className="group flex items-center justify-between gap-3 rounded-md border border-zinc-200 bg-white px-3 py-1.5 text-left transition-colors hover:border-emerald-300 hover:bg-emerald-50/40 disabled:opacity-50"
                >
                  <span className="font-mono text-[12px] text-zinc-800 group-hover:text-emerald-700">
                    {t.u}
                  </span>
                  <span className="text-[10px] text-zinc-500">{t.note}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
