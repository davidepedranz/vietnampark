import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useMemo, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { api } from '@/lib/api'

import { addDays, today } from './date-utils'
import { formatError } from './format-error'

export function NewReservationCard() {
  const queryClient = useQueryClient()
  const reservations = useQuery({
    queryKey: ['me', 'reservations'],
    queryFn: () => api.listReservations(),
  })
  const [newDate, setNewDate] = useState(() => addDays(today(), 2))
  const [error, setError] = useState<string | null>(null)
  const [flash, setFlash] = useState<string | null>(null)

  const monthlyCount = useMemo(() => {
    const yearMonth = today().slice(0, 7)
    return (reservations.data?.reservations ?? []).filter((r) => r.date.startsWith(yearMonth))
      .length
  }, [reservations.data])

  const flashMessage = (msg: string) => {
    setFlash(msg)
    window.setTimeout(() => setFlash((m) => (m === msg ? null : m)), 2200)
  }

  const reserve = useMutation({
    mutationFn: (date: string) => api.createReservation(date),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['me', 'reservations'] })
      queryClient.invalidateQueries({ queryKey: ['availability'] })
      setError(null)
      flashMessage(`Reserved ${newDate}.`)
    },
    onError: (err) => setError(formatError(err)),
  })

  const submit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    setError(null)
    reserve.mutate(newDate)
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>New reservation</CardTitle>
        <CardDescription>1 per day, 10 per month.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="space-y-3">
          <div className="space-y-2">
            <Label htmlFor="rdate">Date</Label>
            <Input
              id="rdate"
              type="date"
              value={newDate}
              onChange={(e) => setNewDate(e.currentTarget.value)}
              min={today()}
              max={addDays(today(), 13)}
            />
          </div>
          {error ? <p className="text-xs text-red-600">{error}</p> : null}
          {flash ? <p className="text-xs text-emerald-700">{flash}</p> : null}
          <div className="flex items-center justify-between">
            <Button type="submit" disabled={reserve.isPending}>
              {reserve.isPending ? 'Reserving...' : 'Reserve'}
            </Button>
            <span className="text-xs text-zinc-500 tabular-nums">
              {monthlyCount} / 10 this month
            </span>
          </div>
        </form>
      </CardContent>
    </Card>
  )
}
