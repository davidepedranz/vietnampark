import { useMutation } from '@tanstack/react-query'
import { useState } from 'react'

import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { api } from '@/lib/api'

type BackendStatus = 'idle' | 'crashed' | 'unreachable'

export function CrashCard() {
  const [armed, setArmed] = useState(false)
  const [backendStatus, setBackendStatus] = useState<BackendStatus>('idle')
  // /api/demo/crash always 500s by design. onError is the success path here:
  // it means the server processed the request, raised, and Sentry's FastAPI
  // integration captured the event. onSuccess would mean someone disarmed it.
  const crashBackend = useMutation({
    mutationFn: () => api.triggerBackendCrash(),
    onError: () => setBackendStatus('crashed'),
    onSuccess: () => setBackendStatus('unreachable'),
  })

  return (
    <Card>
      <CardHeader>
        <CardTitle>Crash</CardTitle>
        <CardDescription>
          Planted exceptions on both ends. The frontend button trips Sentry&apos;s React error
          boundary; the backend button raises in a FastAPI handler so the Python SDK captures it and
          the matching log line carries a <code>sentry_event_id</code>.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="warning" onClick={() => setArmed(true)}>
            Crash the page
          </Button>
          <Button
            variant="warning"
            onClick={() => crashBackend.mutate()}
            disabled={crashBackend.isPending}
          >
            {crashBackend.isPending ? 'Crashing...' : 'Crash the api'}
          </Button>
        </div>
        {backendStatus === 'crashed' ? (
          <div className="text-xs text-zinc-500">
            api returned 500; the event should now be in Sentry.
          </div>
        ) : null}
        {backendStatus === 'unreachable' ? (
          <div className="text-xs text-red-700">
            api did not crash. Someone disarmed the endpoint - check the demo router.
          </div>
        ) : null}
        <CrashTrap armed={armed} />
      </CardContent>
    </Card>
  )
}

function CrashTrap({ armed }: { armed: boolean }) {
  if (armed) {
    const offender = JSON.parse('{"value":null}') as { value: { length: number } }
    return <span>{offender.value.length}</span>
  }
  return null
}
