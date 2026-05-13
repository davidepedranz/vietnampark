import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'
import { api, type ReservationView } from '@/lib/api'

import { today } from './date-utils'
import { formatError } from './format-error'

export function ReservationsCard() {
  const queryClient = useQueryClient()
  const reservations = useQuery({
    queryKey: ['me', 'reservations'],
    queryFn: () => api.listReservations(),
  })
  const [confirmCancel, setConfirmCancel] = useState<ReservationView | null>(null)
  const [flash, setFlash] = useState<string | null>(null)

  const flashMessage = (msg: string) => {
    setFlash(msg)
    window.setTimeout(() => setFlash((m) => (m === msg ? null : m)), 2200)
  }

  const cancel = useMutation({
    mutationFn: (id: number) => api.cancelReservation(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['me', 'reservations'] })
      queryClient.invalidateQueries({ queryKey: ['availability'] })
      flashMessage('Reservation cancelled.')
    },
    onError: (err) => flashMessage(formatError(err)),
  })

  const list = reservations.data?.reservations ?? []

  return (
    <>
      <Card>
        <CardHeader>
          <CardTitle>My reservations</CardTitle>
          <CardDescription>Future reservations can be cancelled.</CardDescription>
        </CardHeader>
        <CardContent className="p-0">
          {flash ? <div className="px-6 pt-2 pb-3 text-xs text-zinc-600">{flash}</div> : null}
          <Table>
            <THead>
              <TR>
                <TH className="pl-6">Date</TH>
                <TH>Status</TH>
                <TH className="pr-6 text-right">Actions</TH>
              </TR>
            </THead>
            <TBody>
              {list.length === 0 ? (
                <TR>
                  <TD className="pl-6 pr-6 text-zinc-500" colSpan={3}>
                    No reservations yet.
                  </TD>
                </TR>
              ) : (
                list.map((r) => (
                  <ReservationRow
                    key={r.id}
                    reservation={r}
                    pending={cancel.isPending && cancel.variables === r.id}
                    onRequestCancel={(reservation) => setConfirmCancel(reservation)}
                  />
                ))
              )}
            </TBody>
          </Table>
        </CardContent>
      </Card>

      <Dialog open={!!confirmCancel} onClose={() => setConfirmCancel(null)}>
        <DialogHeader>
          <DialogTitle>Release this reservation?</DialogTitle>
          <DialogDescription>
            {confirmCancel
              ? `Your reservation for ${confirmCancel.date} will be released and the spot becomes available again.`
              : ''}
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="ghost" onClick={() => setConfirmCancel(null)}>
            Keep reservation
          </Button>
          <Button
            variant="destructive"
            onClick={() => {
              if (confirmCancel) {
                cancel.mutate(confirmCancel.id)
                setConfirmCancel(null)
              }
            }}
            disabled={cancel.isPending}
          >
            {cancel.isPending ? 'Releasing...' : 'Release reservation'}
          </Button>
        </DialogFooter>
      </Dialog>
    </>
  )
}

function ReservationRow({
  reservation,
  pending,
  onRequestCancel,
}: {
  reservation: ReservationView
  pending: boolean
  onRequestCancel: (reservation: ReservationView) => void
}) {
  const used = reservation.expired_at !== null
  const past = reservation.date < today()
  return (
    <TR>
      <TD className="pl-6 font-medium">{reservation.date}</TD>
      <TD>
        {used ? (
          <Badge variant="secondary">Used</Badge>
        ) : past ? (
          <Badge variant="outline">Expired</Badge>
        ) : reservation.date === today() ? (
          <Badge className="border-transparent bg-sky-100 text-sky-800">Today</Badge>
        ) : (
          <Badge variant="success">Upcoming</Badge>
        )}
      </TD>
      <TD className="pr-6 text-right">
        <Button
          variant="destructive"
          size="sm"
          disabled={used || pending}
          onClick={() => onRequestCancel(reservation)}
        >
          {pending ? 'Cancelling...' : 'Cancel'}
        </Button>
      </TD>
    </TR>
  )
}
