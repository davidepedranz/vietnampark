import type { QueryClient } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useState } from 'react'

import { api, SESSION_EXPIRED_EVENT } from '@/lib/api'
import { AuthContext, type AuthSession, readStoredSession, STORAGE_KEY } from '@/lib/auth'

interface AuthProviderProps {
  children: React.ReactNode
  queryClient: QueryClient
}

export function AuthProvider({ children, queryClient }: AuthProviderProps) {
  const [session, setSession] = useState<AuthSession | null>(() => readStoredSession())
  const [signInOpen, setSignInOpen] = useState(false)

  useEffect(() => {
    if (!session) return
    const ms = Date.parse(session.expiresAt) - Date.now()
    if (ms <= 0) {
      setSession(null)
      return
    }
    const handle = window.setTimeout(() => setSession(null), ms)
    return () => window.clearTimeout(handle)
  }, [session])

  // Re-fetch authenticated queries when the session changes; drop everything
  // when it goes away.
  useEffect(() => {
    if (session) {
      queryClient.invalidateQueries()
    } else {
      queryClient.cancelQueries()
      queryClient.removeQueries()
    }
  }, [session, queryClient])

  const signIn = useCallback((next: AuthSession) => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
    setSession(next)
    setSignInOpen(false)
  }, [])

  const openSignIn = useCallback(() => setSignInOpen(true), [])
  const closeSignIn = useCallback(() => setSignInOpen(false), [])

  const signOut = useCallback(() => {
    // Tell the backend to drop the session row; ignore errors (we tear the
    // local session down regardless).
    void api.logout().catch(() => undefined)
    localStorage.removeItem(STORAGE_KEY)
    setSession(null)
  }, [])

  // The api client emits this event when an authenticated request comes back
  // 401, e.g. the session expired server-side before our local timer fired.
  useEffect(() => {
    const onExpired = () => {
      localStorage.removeItem(STORAGE_KEY)
      setSession(null)
    }
    window.addEventListener(SESSION_EXPIRED_EVENT, onExpired)
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, onExpired)
  }, [])

  const value = useMemo(
    () => ({ session, signIn, signOut, signInOpen, openSignIn, closeSignIn }),
    [session, signIn, signOut, signInOpen, openSignIn, closeSignIn],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
