import { useQuery } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { useMemo, useState } from 'react'

import { Badge, type BadgeVariant } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { trackClientEvent } from '@/lib/analytics'
import { ApiError, api, type DemoStatusEntry, type GateDecision } from '@/lib/api'
import { requireAdminBeforeLoad, useRedirectIfNotAdmin } from '@/lib/auth'
import { cn } from '@/lib/cn'
import platesManifest from '@/lib/plates.json'

export const Route = createFileRoute('/demo/simulate')({
  beforeLoad: requireAdminBeforeLoad,
  component: SimulatePage,
})

interface PlateRecord {
  filename: string
  plate: string | null
  recognizable: boolean
  role: 'student' | 'walkup' | 'unknown'
}

const PLATES = platesManifest as PlateRecord[]

const PLATE_IMAGE_URLS = import.meta.glob<{ default: string }>('../assets/plates/*.png', {
  eager: true,
})

function imageUrlFor(filename: string): string | null {
  const match = Object.entries(PLATE_IMAGE_URLS).find(([k]) => k.endsWith(`/${filename}`))
  return match ? match[1].default : null
}

interface ResultState {
  pending?: boolean
  decision?: GateDecision | 'exit_recorded' | 'exit_unrecognized' | 'error'
  ms?: number
  error?: string
}

function SimulatePage() {
  useRedirectIfNotAdmin()
  const [results, setResults] = useState<Record<string, ResultState>>({})
  const apiKey = import.meta.env.VITE_GATE_API_KEY ?? 'demo-only-not-secure'

  const knownPlates = useMemo(() => PLATES.filter((p) => p.plate).map((p) => p.plate as string), [])

  const status = useQuery({
    queryKey: ['demo', 'status', knownPlates],
    queryFn: () => api.getDemoStatus(knownPlates),
    refetchInterval: 5_000,
  })

  const statusByPlate = useMemo(() => {
    const map = new Map<string, DemoStatusEntry>()
    for (const entry of status.data?.plates ?? []) map.set(entry.plate, entry)
    return map
  }, [status.data])

  const trigger = async (record: PlateRecord, action: 'entry' | 'exit') => {
    const url = imageUrlFor(record.filename)
    if (!url) {
      setResults((r) => ({ ...r, [record.filename]: { error: 'image not found' } }))
      return
    }
    setResults((r) => ({ ...r, [record.filename]: { pending: true } }))
    const start = performance.now()
    try {
      const blob = await (await fetch(url)).blob()
      if (action === 'entry') {
        const res = await api.gateEntry(blob, apiKey)
        const ms = Math.round(performance.now() - start)
        setResults((r) => ({ ...r, [record.filename]: { decision: res.decision, ms } }))
        trackClientEvent({
          type: 'simulate_entry',
          plate: record.plate ?? undefined,
          decision: res.decision,
        })
      } else {
        await api.gateExit(blob, apiKey)
        const ms = Math.round(performance.now() - start)
        const decision = record.recognizable ? 'exit_recorded' : 'exit_unrecognized'
        setResults((r) => ({ ...r, [record.filename]: { decision, ms } }))
      }
      status.refetch()
    } catch (err) {
      const ms = Math.round(performance.now() - start)
      const message =
        err instanceof ApiError ? err.message : err instanceof Error ? err.message : 'failed'
      setResults((r) => ({ ...r, [record.filename]: { decision: 'error', ms, error: message } }))
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Simulate gate</h1>
        <p className="mt-1 text-sm text-zinc-500">
          Click <span className="font-medium">Enter</span> or{' '}
          <span className="font-medium">Exit</span> on a thumbnail to POST the image to the gate
          API.
        </p>
      </header>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
        {PLATES.map((p) => {
          const result = results[p.filename]
          const live = p.plate ? statusByPlate.get(p.plate) : undefined
          const registered = live?.registered ?? false
          const username = live?.username ?? null
          const insideNow = live?.currently_inside ?? false
          return (
            <Card key={p.filename} className="overflow-hidden">
              <div className="px-3 py-1.5 bg-zinc-50">
                <PlateThumb record={p} />
              </div>
              <CardContent className="p-4 pt-3 space-y-3">
                <div className="flex flex-wrap gap-1.5">
                  {!p.recognizable ? <Badge variant="secondary">Unreadable</Badge> : null}
                  {registered ? (
                    <Badge variant="outline">@{username}</Badge>
                  ) : p.recognizable ? (
                    <Badge variant="secondary">Walk-up</Badge>
                  ) : null}
                  {p.recognizable ? (
                    insideNow ? (
                      <Badge variant="none" className="border-transparent bg-sky-100 text-sky-800">
                        Inside
                      </Badge>
                    ) : (
                      <Badge
                        variant="none"
                        className="border-transparent bg-amber-100 text-amber-800"
                      >
                        Outside
                      </Badge>
                    )
                  ) : null}
                </div>

                <div className="flex items-center gap-2">
                  <Button
                    size="sm"
                    className="flex-1"
                    onClick={() => trigger(p, 'entry')}
                    disabled={!!result?.pending}
                  >
                    <ArrowRight />
                    Enter
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    className="flex-1"
                    onClick={() => trigger(p, 'exit')}
                    disabled={!!result?.pending}
                  >
                    <ArrowLeft />
                    Exit
                  </Button>
                </div>

                {result?.pending ? (
                  <div className="text-xs text-zinc-500">...</div>
                ) : result?.decision ? (
                  <div className="flex items-center justify-between text-xs">
                    <Badge
                      variant={decisionVariant(result.decision)}
                      className={cn(
                        'font-mono',
                        result.decision === 'error' && 'bg-red-100 text-red-800',
                      )}
                    >
                      {result.decision}
                    </Badge>
                    <span className="font-mono text-zinc-500 tabular-nums">{result.ms} ms</span>
                  </div>
                ) : null}
              </CardContent>
            </Card>
          )
        })}
      </div>
    </div>
  )
}

function decisionVariant(d?: string | null): BadgeVariant {
  if (!d) return 'secondary'
  if (d.startsWith('allow_') || d === 'exit_recorded') return 'success'
  if (d.startsWith('deny_') || d === 'exit_unrecognized' || d === 'error') return 'destructive'
  return 'secondary'
}

function PlateThumb({ record }: { record: PlateRecord }) {
  const url = imageUrlFor(record.filename)
  if (url) {
    return (
      <div className="flex items-stretch rounded-md border border-zinc-200 overflow-hidden bg-white aspect-[16/5]">
        <div className="relative w-[10%] bg-[#1e3a8a]">
          <span className="absolute bottom-1 left-0 right-0 text-center text-amber-400 font-mono text-[10px] font-bold leading-none">
            I
          </span>
        </div>
        <div className="flex-1 bg-[#f8f8f8]">
          <img
            src={url}
            alt={record.plate ?? 'unrecognizable plate'}
            className="w-full h-full object-contain"
          />
        </div>
      </div>
    )
  }
  return (
    <svg
      viewBox="0 0 160 52"
      className="w-full h-auto rounded-md border border-zinc-200 bg-white"
      aria-label={record.plate ?? 'unrecognizable plate'}
    >
      <rect width="160" height="52" fill="#fff" />
      <rect x="0" y="0" width="14" height="52" fill="#1e3a8a" />
      <text
        x="7"
        y="42"
        fontSize="9"
        fill="#fbbf24"
        fontFamily="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
        textAnchor="middle"
        fontWeight="700"
      >
        I
      </text>
      {record.recognizable ? (
        <text
          x="90"
          y="36"
          fontSize="20"
          fill="#0f172a"
          fontFamily="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
          textAnchor="middle"
          fontWeight="700"
          letterSpacing="2"
        >
          {record.plate ?? ''}
        </text>
      ) : (
        <text
          x="90"
          y="34"
          fontSize="10"
          fill="#71717a"
          fontFamily="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
          textAnchor="middle"
        >
          unreadable
        </text>
      )}
    </svg>
  )
}

function ArrowRight() {
  return (
    <svg
      viewBox="0 0 20 20"
      className="h-3.5 w-3.5"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M4 10h12" />
      <path d="M11 5l5 5-5 5" />
    </svg>
  )
}

function ArrowLeft() {
  return (
    <svg
      viewBox="0 0 20 20"
      className="h-3.5 w-3.5"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M16 10H4" />
      <path d="M9 5l-5 5 5 5" />
    </svg>
  )
}
