import { z } from 'zod'

const STORAGE_KEY = 'vietnampark.session'
export const SESSION_EXPIRED_EVENT = 'vietnampark:session-expired'

export class ApiError extends Error {
  readonly status: number
  readonly detail: unknown
  constructor(status: number, message: string, detail?: unknown) {
    super(message)
    this.status = status
    this.detail = detail
  }
}

export const GateDecision = z.enum([
  'allow_reservation',
  'allow_walkup',
  'deny_full',
  'deny_unrecognized',
  'deny_recognizer_error',
  'deny_already_inside',
])
export type GateDecision = z.infer<typeof GateDecision>

export const StatsResponse = z.object({
  taken: z.number().int(),
  free: z.number().int(),
  reserved_today: z.number().int(),
  capacity: z.number().int(),
})
export type StatsResponse = z.infer<typeof StatsResponse>

export const AvailabilityDay = z.object({
  date: z.string(),
  free: z.number().int(),
  reserved: z.number().int(),
})
export const AvailabilityResponse = z.object({ days: z.array(AvailabilityDay) })
export type AvailabilityDay = z.infer<typeof AvailabilityDay>

export const LoginResponse = z.object({
  token: z.string(),
  expires_at: z.string(),
})

export const MeResponse = z.object({
  username: z.string(),
  plate: z.string().nullable(),
  currently_inside: z.boolean(),
})
export type MeResponse = z.infer<typeof MeResponse>

export const ReservationView = z.object({
  id: z.number().int(),
  date: z.string(),
  created_at: z.string(),
  expired_at: z.string().nullable(),
})
export const ListReservationsResponse = z.object({ reservations: z.array(ReservationView) })
export type ReservationView = z.infer<typeof ReservationView>

export const CreateReservationResponse = z.object({ reservation: ReservationView })

export const GateHistoryEntry = z.object({
  kind: z.enum(['entry', 'exit']),
  plate: z.string(),
  decision: GateDecision.nullable(),
  timestamp: z.string(),
})
export const GateHistoryResponse = z.object({ entries: z.array(GateHistoryEntry) })
export type GateHistoryEntry = z.infer<typeof GateHistoryEntry>

export const DemoStatusEntry = z.object({
  plate: z.string(),
  registered: z.boolean(),
  username: z.string().nullable(),
  currently_inside: z.boolean(),
})
export const DemoStatusResponse = z.object({ plates: z.array(DemoStatusEntry) })
export type DemoStatusEntry = z.infer<typeof DemoStatusEntry>

export const LoadTarget = z.enum([
  'stats',
  'availability',
  'reservation',
  'gate_entry',
  'gate_exit',
])
export type LoadTarget = z.infer<typeof LoadTarget>

export const LoadStartedResponse = z.object({
  job: z.object({
    target: LoadTarget,
    shape: z.enum(['spike', 'burst']),
  }),
})
export type LoadStartedResponse = z.infer<typeof LoadStartedResponse>

export const PlateRecognizerConfigResponse = z.object({
  latency_ms: z.number().int(),
  error_rate: z.number(),
})
export type PlateRecognizerConfigResponse = z.infer<typeof PlateRecognizerConfigResponse>

export const WorkerConfigResponse = z.object({
  fail_runs: z.boolean(),
})
export type WorkerConfigResponse = z.infer<typeof WorkerConfigResponse>

export const WorkerRunResponse = z.object({
  expired_count: z.number().int(),
  duration_ms: z.number(),
  success: z.boolean(),
})

export const GateEntryResponse = z.object({ decision: GateDecision })

interface FetchOptions extends Omit<RequestInit, 'body'> {
  body?: BodyInit | Record<string, unknown> | null
}

function authToken(): string | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    return (JSON.parse(raw) as { token?: string }).token ?? null
  } catch {
    return null
  }
}

async function rawFetch(path: string, init: FetchOptions): Promise<Response> {
  const headers = new Headers(init.headers ?? {})
  let body: BodyInit | null | undefined

  if (init.body !== undefined && init.body !== null) {
    if (
      typeof init.body === 'string' ||
      init.body instanceof FormData ||
      init.body instanceof Blob ||
      init.body instanceof ArrayBuffer ||
      init.body instanceof URLSearchParams
    ) {
      body = init.body
    } else {
      body = JSON.stringify(init.body)
      if (!headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
    }
  }

  const token = authToken()
  const sentBearer = !!token && !headers.has('Authorization')
  if (sentBearer) headers.set('Authorization', `Bearer ${token}`)

  const res = await fetch(path, { ...init, headers, body })
  if (res.status === 401 && sentBearer) {
    window.dispatchEvent(new CustomEvent(SESSION_EXPIRED_EVENT))
  }
  return res
}

async function readError(res: Response): Promise<ApiError> {
  let detail: unknown = null
  const text = await res.text()
  try {
    detail = JSON.parse(text)
  } catch {
    detail = text
  }
  return new ApiError(res.status, `${res.status} ${res.statusText}`, detail)
}

async function request<T>(path: string, schema: z.ZodType<T>, init: FetchOptions = {}): Promise<T> {
  const res = await rawFetch(path, init)
  if (res.status === 204) return schema.parse(undefined)
  if (!res.ok) throw await readError(res)
  return schema.parse(await res.json())
}

async function requestVoid(path: string, init: FetchOptions = {}): Promise<void> {
  const res = await rawFetch(path, init)
  if (!res.ok) throw await readError(res)
}

export const api = {
  getStats: () => request('/api/stats', StatsResponse),
  getAvailability: () => request('/api/availability', AvailabilityResponse),
  login: (username: string) =>
    request('/api/auth/login', LoginResponse, {
      method: 'POST',
      body: { username },
    }),
  logout: () => requestVoid('/api/auth/logout', { method: 'POST' }),
  getMe: () => request('/api/me', MeResponse),
  setPlate: (plate: string) =>
    request('/api/me/plate', MeResponse, { method: 'PUT', body: { plate } }),
  removePlate: () => request('/api/me/plate', MeResponse, { method: 'DELETE' }),
  listReservations: () => request('/api/me/reservations', ListReservationsResponse),
  createReservation: (date: string) =>
    request('/api/me/reservations', CreateReservationResponse, {
      method: 'POST',
      body: { date },
    }),
  cancelReservation: (id: number) =>
    requestVoid(`/api/me/reservations/${id}`, { method: 'DELETE' }),
  getGateHistory: () => request('/api/me/gate-history', GateHistoryResponse),
  getDemoStatus: (plates: string[]) => {
    const params = new URLSearchParams()
    for (const plate of plates) params.append('plates', plate)
    return request(`/api/demo/status?${params.toString()}`, DemoStatusResponse)
  },
  getPlateRecognizerConfig: () =>
    request('/api/demo/config/plate-recognizer', PlateRecognizerConfigResponse),
  setPlateRecognizerConfig: (body: { latency_ms?: number; error_rate?: number }) =>
    requestVoid('/api/demo/config/plate-recognizer', { method: 'POST', body }),
  getWorkerConfig: () => request('/api/demo/config/worker', WorkerConfigResponse),
  setWorkerConfig: (fail_runs: boolean) =>
    requestVoid('/api/demo/config/worker', { method: 'POST', body: { fail_runs } }),
  triggerWorkerRun: () => request('/api/demo/worker/run', WorkerRunResponse, { method: 'POST' }),
  startLoadSpike: (target: LoadTarget, n: number, concurrency: number) =>
    request('/api/demo/load/spike', LoadStartedResponse, {
      method: 'POST',
      body: { target, n, concurrency },
    }),
  startLoadBurst: (target: LoadTarget, rps: number, duration_seconds: number) =>
    request('/api/demo/load/burst', LoadStartedResponse, {
      method: 'POST',
      body: { target, rps, duration_seconds },
    }),
  triggerBackendCrash: () => requestVoid('/api/demo/crash', { method: 'POST' }),
  resetData: () => requestVoid('/api/demo/reset', { method: 'POST' }),
  seedData: (scale: 'normal' | 'big' = 'normal') =>
    requestVoid(`/api/demo/seed?scale=${scale}`, { method: 'POST' }),
  gateEntry: (image: Blob, apiKey: string) => {
    const form = new FormData()
    form.append('image', image, 'plate.png')
    return request('/api/gate/entry', GateEntryResponse, {
      method: 'POST',
      headers: { 'X-API-Key': apiKey },
      body: form,
    })
  },
  gateExit: (image: Blob, apiKey: string) => {
    const form = new FormData()
    form.append('image', image, 'plate.png')
    return requestVoid('/api/gate/exit', {
      method: 'POST',
      headers: { 'X-API-Key': apiKey },
      body: form,
    })
  },
  trackEvent: (event: { type: string; [k: string]: unknown }) =>
    requestVoid('/api/events', { method: 'POST', body: event }),
}
