import { Card, CardContent } from '@/components/ui/card'
import type { StatsResponse } from '@/lib/api'
import { cn } from '@/lib/cn'

export function OccupancyHero({ stats }: { stats: StatsResponse }) {
  const pct = (n: number) => (n / stats.capacity) * 100
  const used = stats.taken + stats.reserved_today
  const segments = [
    {
      key: 'taken',
      label: 'Taken',
      value: stats.taken,
      color: 'bg-emerald-600',
      dot: 'bg-emerald-600',
      sub: 'currently inside',
    },
    {
      key: 'reserved',
      label: 'Reserved',
      value: stats.reserved_today,
      color: 'bg-emerald-300',
      dot: 'bg-emerald-300',
      sub: 'not yet arrived',
    },
    {
      key: 'free',
      label: 'Free',
      value: stats.free,
      color: 'bg-slate-100',
      dot: 'bg-slate-300 ring-1 ring-slate-300',
      sub: 'still bookable',
    },
  ]
  return (
    <Card className="overflow-hidden">
      <CardContent className="p-8 sm:p-10">
        <div className="flex items-center justify-between gap-6">
          <div className="flex items-center gap-3 text-xs uppercase tracking-[0.14em] text-slate-500">
            <span className="relative inline-flex h-2 w-2">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-60" />
              <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500" />
            </span>
            Right now
          </div>
          <span className="font-mono text-xs text-slate-400 tabular-nums">
            updated {new Date().toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}
          </span>
        </div>

        <div className="mt-8 flex flex-wrap items-end justify-between gap-6">
          <div>
            <div className="flex items-baseline gap-3">
              <span className="font-mono text-6xl font-semibold tabular-nums tracking-tight">
                {stats.free}
              </span>
              <span className="text-sm text-slate-500">free of {stats.capacity} spots</span>
            </div>
            <div className="mt-2 text-sm text-slate-500">
              {used} of {stats.capacity} accounted for ({Math.round(pct(used))}% occupancy)
            </div>
          </div>
        </div>

        <div className="mt-8 flex h-3 w-full overflow-hidden rounded-full bg-slate-100">
          {segments.map((seg, idx) => (
            <div
              key={seg.key}
              className={cn('h-full', seg.color, idx !== 0 && 'border-l-2 border-white')}
              style={{ width: `${pct(seg.value)}%` }}
              title={`${seg.label}: ${seg.value}`}
            />
          ))}
        </div>

        <div className="mt-8 grid grid-cols-3 gap-6">
          {segments.map((seg) => (
            <div key={seg.key} className="flex items-start gap-3">
              <span className={cn('mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full', seg.dot)} />
              <div className="min-w-0">
                <div className="flex items-baseline gap-1.5">
                  <span className="font-mono text-2xl font-semibold tabular-nums">{seg.value}</span>
                  <span className="text-xs text-slate-400 tabular-nums">/ {stats.capacity}</span>
                </div>
                <div className="text-xs font-medium text-slate-700">{seg.label}</div>
                <div className="text-xs text-slate-500">{seg.sub}</div>
              </div>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}

export function SkeletonHero() {
  return (
    <Card className="overflow-hidden">
      <CardContent className="p-8 sm:p-10">
        <div className="h-32 animate-pulse rounded-md bg-slate-100" />
      </CardContent>
    </Card>
  )
}
