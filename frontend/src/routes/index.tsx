import { useQuery } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { useState } from 'react'

import { type AvailabilityDay, api } from '@/lib/api'

import { AvailabilityTable } from './-stats/availability-table'
import { OccupancyHero, SkeletonHero } from './-stats/occupancy-hero'
import { ReservationConfirmDialog } from './-stats/reservation-confirm-dialog'

export const Route = createFileRoute('/')({
  component: StatsPage,
})

function StatsPage() {
  const [bookFor, setBookFor] = useState<AvailabilityDay | null>(null)

  const stats = useQuery({
    queryKey: ['stats'],
    queryFn: () => api.getStats(),
    refetchInterval: 5_000,
  })

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Parking</h1>
        <p className="mt-1 text-sm text-slate-500">
          Live availability for Povo&apos;s Vietnam park. Updated every few seconds.
        </p>
      </header>

      {stats.data ? <OccupancyHero stats={stats.data} /> : <SkeletonHero />}

      <AvailabilityTable onRequestBook={setBookFor} />

      <ReservationConfirmDialog day={bookFor} onClose={() => setBookFor(null)} />
    </div>
  )
}
