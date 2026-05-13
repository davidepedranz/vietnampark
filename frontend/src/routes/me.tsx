import { useQuery } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'

import { Badge } from '@/components/ui/badge'
import { api } from '@/lib/api'
import { useAuth } from '@/lib/auth'

import { GateHistoryCard } from './-me/gate-history-card'
import { MeEmpty } from './-me/me-empty'
import { NewReservationCard } from './-me/new-reservation-card'
import { PlateCard } from './-me/plate-card'
import { ReservationsCard } from './-me/reservations-card'

export const Route = createFileRoute('/me')({
  component: MeRoute,
})

function MeRoute() {
  const auth = useAuth()
  if (!auth.session) return <MeEmpty />
  return <MePage />
}

function MePage() {
  const auth = useAuth()
  const me = useQuery({ queryKey: ['me'], queryFn: () => api.getMe() })

  return (
    <div className="space-y-6">
      <header className="flex items-end justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">My account</h1>
          <p className="mt-1 text-sm text-zinc-500">
            Signed in as <span className="font-mono">{auth.session?.username}</span>
          </p>
        </div>
        {me.data?.currently_inside ? (
          <Badge variant="success">Currently inside</Badge>
        ) : (
          <Badge variant="outline">Not parked</Badge>
        )}
      </header>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <PlateCard />
        <NewReservationCard />
      </div>

      <ReservationsCard />

      <GateHistoryCard />
    </div>
  )
}
