import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { type ReservationOutcome, trackClientEvent } from '@/lib/analytics'
import { ApiError, type AvailabilityDay, api } from '@/lib/api'

import { formatDayLabel } from './format-day-label'

export function ReservationConfirmDialog({
  day,
  onClose,
}: {
  day: AvailabilityDay | null
  onClose: () => void
}) {
  const queryClient = useQueryClient()
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (day) setError(null)
  }, [day])

  const reserve = useMutation({
    mutationFn: (date: string) => api.createReservation(date),
    onSuccess: (_data, date) => {
      trackClientEvent({ type: 'reservation_attempt', date, outcome: 'success' })
      queryClient.invalidateQueries({ queryKey: ['me', 'reservations'] })
      queryClient.invalidateQueries({ queryKey: ['availability'] })
      setError(null)
      onClose()
    },
    onError: (err, date) => {
      trackClientEvent({
        type: 'reservation_attempt',
        date,
        outcome: reservationOutcomeFor(err),
      })
      if (err instanceof ApiError) {
        setError(
          typeof err.detail === 'object' && err.detail !== null && 'detail' in err.detail
            ? String((err.detail as { detail?: unknown }).detail)
            : err.message,
        )
      } else {
        setError('Reservation failed')
      }
    },
  })

  return (
    <Dialog open={!!day} onClose={onClose}>
      <DialogHeader>
        <DialogTitle>Reserve a spot</DialogTitle>
        <DialogDescription>
          Confirm your reservation for {day ? formatDayLabel(day.date) : ''}. Your registered plate
          will be allowed at the gate that day.
        </DialogDescription>
      </DialogHeader>
      {error ? <p className="mt-2 text-xs text-red-600">{error}</p> : null}
      <DialogFooter>
        <Button variant="ghost" onClick={onClose}>
          Cancel
        </Button>
        <Button onClick={() => day && reserve.mutate(day.date)} disabled={reserve.isPending}>
          {reserve.isPending ? 'Reserving...' : 'Confirm reservation'}
        </Button>
      </DialogFooter>
    </Dialog>
  )
}

function reservationOutcomeFor(err: unknown): ReservationOutcome {
  if (err instanceof ApiError) {
    if (err.status === 429) return 'rate_limited'
    if (err.status === 409) return 'duplicate'
  }
  return 'duplicate'
}
