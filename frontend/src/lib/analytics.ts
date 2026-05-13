import type { GateDecision } from './api'
import { api } from './api'

export type ReservationOutcome = 'success' | 'rate_limited' | 'duplicate'

interface PageViewEvent {
  type: 'page_view'
  path: string
  referrer?: string
}

interface ReservationAttemptEvent {
  type: 'reservation_attempt'
  date: string
  outcome: ReservationOutcome
}

interface SimulateEntryEvent {
  type: 'simulate_entry'
  plate?: string
  decision: GateDecision
}

interface ErrorEvent {
  type: 'error'
  message: string
  stack?: string
  url: string
}

type ClientEvent = PageViewEvent | ReservationAttemptEvent | SimulateEntryEvent | ErrorEvent

export function trackClientEvent(event: ClientEvent): void {
  api.trackEvent({ ...event }).catch(() => {
    // Analytics is best-effort: never let an ingest failure surface to the UI.
  })
}
