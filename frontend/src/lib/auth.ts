import { type NavigateOptions, redirect, useNavigate } from '@tanstack/react-router'
import { createContext, useContext, useEffect } from 'react'

export interface AuthSession {
  token: string
  username: string
  expiresAt: string
}

export interface AuthContextValue {
  session: AuthSession | null
  signIn: (session: AuthSession) => void
  signOut: () => void
  signInOpen: boolean
  openSignIn: () => void
  closeSignIn: () => void
}

export const AuthContext = createContext<AuthContextValue | null>(null)
export const STORAGE_KEY = 'vietnampark.session'

export function readStoredSession(): AuthSession | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    const parsed = JSON.parse(raw) as AuthSession
    if (!parsed.token || !parsed.username || !parsed.expiresAt) return null
    if (Date.parse(parsed.expiresAt) <= Date.now()) {
      localStorage.removeItem(STORAGE_KEY)
      return null
    }
    return parsed
  } catch {
    return null
  }
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within an AuthProvider')
  return ctx
}

export function isAdminSession(session: AuthSession | null): boolean {
  return session?.username === 'admin'
}

const ADMIN_REDIRECT: NavigateOptions = { to: '/' }

export function requireAdminBeforeLoad(): void {
  if (!isAdminSession(readStoredSession())) {
    throw redirect(ADMIN_REDIRECT)
  }
}

export function useRedirectIfNotAdmin(): void {
  const auth = useAuth()
  const navigate = useNavigate()
  useEffect(() => {
    if (!isAdminSession(auth.session)) {
      void navigate(ADMIN_REDIRECT)
    }
  }, [auth.session, navigate])
}
