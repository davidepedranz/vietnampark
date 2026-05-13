import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { createFileRoute } from '@tanstack/react-router'
import { useEffect, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import {
  ApiError,
  api,
  type LoadTarget,
  type PlateRecognizerConfigResponse,
  type WorkerConfigResponse,
} from '@/lib/api'
import { requireAdminBeforeLoad, useRedirectIfNotAdmin } from '@/lib/auth'

import { CrashCard } from './-demo-settings/crash-card'

export const Route = createFileRoute('/demo/settings')({
  beforeLoad: requireAdminBeforeLoad,
  component: SettingsPage,
})

function SettingsPage() {
  useRedirectIfNotAdmin()
  const queryClient = useQueryClient()
  const [latency, setLatency] = useState(0)
  const [errorRate, setErrorRate] = useState(0)
  const [seededFromLive, setSeededFromLive] = useState(false)
  const [loadTarget, setLoadTarget] = useState<LoadTarget>('gate_entry')
  const [spikeN, setSpikeN] = useState(1000)
  const [spikeC, setSpikeC] = useState(10)
  const [burstRps, setBurstRps] = useState(5)
  const [burstDuration, setBurstDuration] = useState(300)
  const [confirmAction, setConfirmAction] = useState<'seed-normal' | 'seed-big' | 'reset' | null>(
    null,
  )
  const [toast, setToast] = useState<{ kind: 'ok' | 'err'; msg: string } | null>(null)

  const flash = (kind: 'ok' | 'err', msg: string) => {
    setToast({ kind, msg })
    window.setTimeout(() => setToast(null), 2500)
  }

  const plateConfigKey = ['demo', 'config', 'plate-recognizer'] as const
  const workerConfigKey = ['demo', 'config', 'worker'] as const

  const plateConfig = useQuery({
    queryKey: plateConfigKey,
    queryFn: () => api.getPlateRecognizerConfig(),
  })

  const workerConfig = useQuery({
    queryKey: workerConfigKey,
    queryFn: () => api.getWorkerConfig(),
  })

  useEffect(() => {
    if (!seededFromLive && plateConfig.data) {
      setLatency(plateConfig.data.latency_ms)
      setErrorRate(Math.round(plateConfig.data.error_rate * 100))
      setSeededFromLive(true)
    }
  }, [plateConfig.data, seededFromLive])

  const applyPlateRecognizer = useMutation({
    mutationFn: () =>
      api.setPlateRecognizerConfig({
        latency_ms: Number.isFinite(latency) ? latency : 0,
        error_rate: Number.isFinite(errorRate) ? errorRate / 100 : 0,
      }),
    onSuccess: () => {
      flash('ok', 'Plate recognizer config applied.')
      queryClient.invalidateQueries({ queryKey: plateConfigKey })
    },
    onError: (err) => flash('err', formatError(err)),
  })

  const setWorkerKnob = useMutation({
    mutationFn: (next: boolean) => api.setWorkerConfig(next),
    onSuccess: (_v, next) => {
      flash('ok', `Worker fail-runs ${next ? 'enabled' : 'disabled'}.`)
      queryClient.invalidateQueries({ queryKey: workerConfigKey })
    },
    onError: (err) => flash('err', formatError(err)),
  })

  const runWorker = useMutation({
    mutationFn: () => api.triggerWorkerRun(),
    onSuccess: (res) =>
      flash(
        'ok',
        `Worker run: ${res.success ? 'ok' : 'failed'}, expired=${res.expired_count}, ${Math.round(res.duration_ms)} ms`,
      ),
    onError: (err) => flash('err', formatError(err)),
  })

  const startSpike = useMutation({
    mutationFn: () => api.startLoadSpike(loadTarget, spikeN, spikeC),
    onSuccess: (res) =>
      flash('ok', `Spike started against /${res.job.target} (n=${spikeN}, c=${spikeC}).`),
    onError: (err) => flash('err', formatError(err)),
  })

  const startBurst = useMutation({
    mutationFn: () => api.startLoadBurst(loadTarget, burstRps, burstDuration),
    onSuccess: (res) =>
      flash(
        'ok',
        `Burst started against /${res.job.target} (~${burstRps} rps for ${burstDuration}s).`,
      ),
    onError: (err) => flash('err', formatError(err)),
  })

  const seed = useMutation({
    mutationFn: (scale: 'normal' | 'big') => api.seedData(scale),
    onSuccess: (_v, scale) =>
      flash('ok', scale === 'big' ? 'Big-scale seed complete.' : 'Seed complete.'),
    onError: (err) => flash('err', formatError(err)),
  })

  const reset = useMutation({
    mutationFn: () => api.resetData(),
    onSuccess: () => flash('ok', 'All data reset.'),
    onError: (err) => flash('err', formatError(err)),
  })

  const confirm = () => {
    if (confirmAction === 'seed-normal') seed.mutate('normal')
    else if (confirmAction === 'seed-big') seed.mutate('big')
    else if (confirmAction === 'reset') reset.mutate()
    setConfirmAction(null)
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Demo Settings</h1>
        <p className="mt-1 text-sm text-zinc-500">Inject failures and drive demo state.</p>
      </header>

      {toast ? (
        <div
          className={
            toast.kind === 'ok'
              ? 'rounded-md border border-emerald-200 bg-emerald-50 px-3 py-2 text-sm text-emerald-800'
              : 'rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800'
          }
        >
          {toast.msg}
        </div>
      ) : null}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Plate recognizer</CardTitle>
            <CardDescription>Inject latency and errors on the vendor service.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-2">
                <Label htmlFor="lat">Latency (ms)</Label>
                <Input
                  id="lat"
                  type="number"
                  min={0}
                  step={50}
                  value={latency}
                  onChange={(e) => setLatency(Number(e.currentTarget.value))}
                />
              </div>
              <div className="space-y-2">
                <Label htmlFor="err">Error rate (%)</Label>
                <Input
                  id="err"
                  type="number"
                  min={0}
                  max={100}
                  step={5}
                  value={errorRate}
                  onChange={(e) => setErrorRate(Number(e.currentTarget.value))}
                />
              </div>
            </div>
            <div className="text-xs text-zinc-500 font-mono">
              Live: {plateConfigSummary(plateConfig.data, plateConfig.isLoading)}
            </div>
            <div className="flex items-center gap-2">
              <Button
                onClick={() => applyPlateRecognizer.mutate()}
                disabled={applyPlateRecognizer.isPending}
              >
                {applyPlateRecognizer.isPending ? 'Applying...' : 'Apply'}
              </Button>
              <Button
                variant="ghost"
                onClick={() => {
                  setLatency(0)
                  setErrorRate(0)
                }}
              >
                Reset
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Expiration worker</CardTitle>
            <CardDescription>Silent-failure demo. Watch the last_success gauge.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between rounded-md border border-zinc-200 p-3">
              <div>
                <div className="text-sm font-medium">Fail every run</div>
                <div className="text-xs text-zinc-500">Worker raises before completing.</div>
              </div>
              <Switch
                checked={workerConfig.data?.fail_runs ?? false}
                disabled={setWorkerKnob.isPending || workerConfig.isLoading}
                onCheckedChange={(next) => setWorkerKnob.mutate(next)}
              />
            </div>
            <div className="text-xs text-zinc-500 font-mono">
              Live: {workerConfigSummary(workerConfig.data, workerConfig.isLoading)}
            </div>
            <Button
              variant="outline"
              onClick={() => runWorker.mutate()}
              disabled={runWorker.isPending}
            >
              {runWorker.isPending ? 'Running...' : 'Run now'}
            </Button>
          </CardContent>
        </Card>

        <Card className="lg:row-span-2">
          <CardHeader>
            <CardTitle>Load generator</CardTitle>
            <CardDescription>
              Drive in-process traffic against one API endpoint. Spike = N bounded requests, Burst =
              sustained rps for a duration.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="load-target">Target endpoint</Label>
              <select
                id="load-target"
                value={loadTarget}
                onChange={(e) => setLoadTarget(e.currentTarget.value as LoadTarget)}
                className="flex h-9 w-full rounded-md border border-zinc-200 bg-white px-3 py-1 text-sm shadow-xs focus-visible:outline-hidden focus-visible:ring-2 focus-visible:ring-zinc-400"
              >
                <option value="stats">/api/stats</option>
                <option value="availability">/api/availability</option>
                <option value="reservation">/api/me/reservations</option>
                <option value="gate_entry">/api/gate/entry</option>
                <option value="gate_exit">/api/gate/exit</option>
              </select>
            </div>

            <div className="rounded-md border border-zinc-200 p-3 space-y-3">
              <div className="text-sm font-medium">Short spike</div>
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-2">
                  <Label htmlFor="n">Requests</Label>
                  <Input
                    id="n"
                    type="number"
                    min={1}
                    max={1000}
                    value={spikeN}
                    onChange={(e) => setSpikeN(Number(e.currentTarget.value))}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="c">Concurrency</Label>
                  <Input
                    id="c"
                    type="number"
                    min={1}
                    max={100}
                    value={spikeC}
                    onChange={(e) => setSpikeC(Number(e.currentTarget.value))}
                  />
                </div>
              </div>
              <Button onClick={() => startSpike.mutate()} disabled={startSpike.isPending}>
                {startSpike.isPending ? 'Starting...' : 'Fire spike'}
              </Button>
            </div>

            <div className="rounded-md border border-zinc-200 p-3 space-y-3">
              <div className="text-sm font-medium">Sustained burst</div>
              <div className="grid grid-cols-2 gap-3">
                <div className="space-y-2">
                  <Label htmlFor="rps">Rate (rps)</Label>
                  <Input
                    id="rps"
                    type="number"
                    min={1}
                    max={200}
                    value={burstRps}
                    onChange={(e) => setBurstRps(Number(e.currentTarget.value))}
                  />
                </div>
                <div className="space-y-2">
                  <Label htmlFor="dur">Duration (s)</Label>
                  <Input
                    id="dur"
                    type="number"
                    min={1}
                    max={600}
                    value={burstDuration}
                    onChange={(e) => setBurstDuration(Number(e.currentTarget.value))}
                  />
                </div>
              </div>
              <Button onClick={() => startBurst.mutate()} disabled={startBurst.isPending}>
                {startBurst.isPending ? 'Starting...' : 'Start burst'}
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Data</CardTitle>
            <CardDescription>
              Reset or reseed the database. Big-scale takes ~10 seconds and is what makes the
              /api/me/gate-history slow-query demo visibly slow.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="outline"
                onClick={() => setConfirmAction('seed-normal')}
                disabled={seed.isPending}
              >
                {seed.isPending && seed.variables === 'normal' ? 'Seeding...' : 'Seed (normal)'}
              </Button>
              <Button
                variant="outline"
                onClick={() => setConfirmAction('seed-big')}
                disabled={seed.isPending}
              >
                {seed.isPending && seed.variables === 'big' ? 'Seeding...' : 'Seed (big)'}
              </Button>
              <Button
                variant="destructive"
                onClick={() => setConfirmAction('reset')}
                disabled={reset.isPending}
              >
                {reset.isPending ? 'Resetting...' : 'Reset all'}
              </Button>
            </div>
          </CardContent>
        </Card>

        <CrashCard />
      </div>

      <Dialog open={!!confirmAction} onClose={() => setConfirmAction(null)}>
        <DialogHeader>
          <DialogTitle>{confirmDialogTitle(confirmAction)}</DialogTitle>
          <DialogDescription>{confirmDialogDescription(confirmAction)}</DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="ghost" onClick={() => setConfirmAction(null)}>
            Cancel
          </Button>
          <Button variant={confirmAction === 'reset' ? 'destructive' : 'default'} onClick={confirm}>
            {confirmAction === 'reset' ? 'Reset everything' : 'Reseed now'}
          </Button>
        </DialogFooter>
      </Dialog>
    </div>
  )
}

function formatError(err: unknown): string {
  if (err instanceof ApiError) {
    if (err.detail && typeof err.detail === 'object' && 'detail' in err.detail) {
      return String((err.detail as { detail?: unknown }).detail)
    }
    return err.message
  }
  if (err instanceof Error) return err.message
  return 'Request failed'
}

function plateConfigSummary(
  data: PlateRecognizerConfigResponse | undefined,
  loading: boolean,
): string {
  if (loading || !data) return 'loading...'
  return `latency=${data.latency_ms}ms, error_rate=${Math.round(data.error_rate * 100)}%`
}

function workerConfigSummary(data: WorkerConfigResponse | undefined, loading: boolean): string {
  if (loading || !data) return 'loading...'
  return `fail_runs=${data.fail_runs}`
}

function confirmDialogTitle(action: 'seed-normal' | 'seed-big' | 'reset' | null): string {
  if (action === 'reset') return 'Reset all data?'
  if (action === 'seed-big') return 'Reseed at big scale?'
  return 'Reseed at normal scale?'
}

function confirmDialogDescription(action: 'seed-normal' | 'seed-big' | 'reset' | null): string {
  if (action === 'reset') {
    return 'This wipes every plate, reservation, and gate event. The action cannot be undone.'
  }
  if (action === 'seed-big') {
    return 'Inserts ~1000 users and ~4M gate events. Takes about 10 seconds. Required for the /api/me/gate-history slow-query demo to be visibly slow (~80-100 ms per call).'
  }
  return 'Inserts ~200 users and a few thousand gate events. Seeds in a few seconds. The slow-query demo will still run but will not be visibly slow at this scale.'
}
