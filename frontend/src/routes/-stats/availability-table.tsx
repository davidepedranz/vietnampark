import { useQuery } from '@tanstack/react-query'
import { useMemo } from 'react'

import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'
import { type AvailabilityDay, api } from '@/lib/api'
import { useAuth } from '@/lib/auth'
import { cn } from '@/lib/cn'

import { formatDayLabel } from './format-day-label'

export function AvailabilityTable({
  onRequestBook,
}: {
  onRequestBook: (day: AvailabilityDay) => void
}) {
  const auth = useAuth()
  const isAdmin = auth.session?.username === 'admin'

  const stats = useQuery({
    queryKey: ['stats'],
    queryFn: () => api.getStats(),
    refetchInterval: 5_000,
  })

  const availability = useQuery({
    queryKey: ['availability'],
    queryFn: () => api.getAvailability(),
    refetchInterval: 10_000,
  })

  const myReservations = useQuery({
    queryKey: ['me', 'reservations'],
    queryFn: () => api.listReservations(),
    enabled: !!auth.session && !isAdmin,
  })

  const reservedDates = useMemo(() => {
    const set = new Set<string>()
    for (const r of myReservations.data?.reservations ?? []) {
      if (r.expired_at === null) set.add(r.date)
    }
    return set
  }, [myReservations.data])

  return (
    <Card>
      <CardHeader>
        <CardTitle>14-day availability</CardTitle>
        <CardDescription>Reservations vs free spots, per day.</CardDescription>
      </CardHeader>
      <CardContent className="p-0">
        <Table>
          <THead>
            <TR>
              <TH className="pl-6">Date</TH>
              <TH className="hidden md:table-cell">Booked</TH>
              <TH className="hidden md:table-cell">Free</TH>
              <TH className="w-[35%]">Occupancy</TH>
              <TH className="hidden md:table-cell">Status</TH>
              <TH className="pr-6 text-right">Action</TH>
            </TR>
          </THead>
          <TBody>
            {availability.data?.days.map((d) => {
              const capacity = stats.data?.capacity ?? 100
              const pct = Math.round((d.reserved / capacity) * 100)
              const isFull = d.free <= 0
              const alreadyBooked = reservedDates.has(d.date)
              return (
                <TR key={d.date}>
                  <TD className="pl-6 font-medium">{formatDayLabel(d.date)}</TD>
                  <TD className="hidden md:table-cell font-mono tabular-nums">{d.reserved}</TD>
                  <TD className="hidden md:table-cell font-mono tabular-nums text-slate-600">
                    {d.free}
                  </TD>
                  <TD>
                    <div className="flex items-center gap-3">
                      <div className="h-1.5 w-full max-w-[260px] rounded-full bg-slate-100 overflow-hidden">
                        <div className="h-full bg-emerald-600" style={{ width: `${pct}%` }} />
                      </div>
                      <span className="font-mono text-xs text-slate-500 tabular-nums w-9">
                        {pct}%
                      </span>
                    </div>
                  </TD>
                  <TD className="hidden md:table-cell">
                    <StatusBadge free={d.free} pct={pct} />
                  </TD>
                  <TD className="pr-6 text-right">
                    {isFull ? (
                      <span className="inline-flex items-center justify-center rounded-full px-3 h-7 text-xs font-medium bg-rose-50 text-rose-700 border border-rose-100">
                        Full
                      </span>
                    ) : alreadyBooked ? (
                      <span className="inline-flex items-center gap-1 rounded-full px-3 h-7 text-xs font-medium bg-emerald-50 text-emerald-700 border border-emerald-100">
                        <CheckIcon />
                        Booked
                      </span>
                    ) : (
                      <button
                        type="button"
                        onClick={() => {
                          if (!auth.session) {
                            auth.openSignIn()
                            return
                          }
                          if (isAdmin) return
                          onRequestBook(d)
                        }}
                        disabled={isAdmin}
                        className={cn(
                          'inline-flex items-center gap-1 rounded-full px-3 h-7 text-xs font-medium border border-slate-300 text-slate-700 transition-colors',
                          isAdmin
                            ? 'opacity-50 cursor-not-allowed'
                            : 'hover:border-emerald-600 hover:text-emerald-700 hover:bg-emerald-50',
                        )}
                      >
                        <PlusIcon />
                        Book
                      </button>
                    )}
                  </TD>
                </TR>
              )
            })}
          </TBody>
        </Table>
      </CardContent>
    </Card>
  )
}

function StatusBadge({ free, pct }: { free: number; pct: number }) {
  const cls = 'w-20 justify-center px-1.5 py-0'
  if (free === 0)
    return (
      <Badge variant="destructive" className={cls}>
        Full
      </Badge>
    )
  if (pct >= 90)
    return (
      <Badge variant="warning" className={cls}>
        Limited
      </Badge>
    )
  return (
    <Badge variant="success" className={cls}>
      Available
    </Badge>
  )
}

function CheckIcon() {
  return (
    <svg
      viewBox="0 0 16 16"
      className="h-3 w-3"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M3.5 8.5l3 3 6-7" />
    </svg>
  )
}

function PlusIcon() {
  return (
    <svg
      viewBox="0 0 16 16"
      className="h-3 w-3"
      fill="none"
      stroke="currentColor"
      strokeWidth="2.5"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M8 3v10M3 8h10" />
    </svg>
  )
}
