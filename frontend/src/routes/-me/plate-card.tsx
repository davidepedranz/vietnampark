import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useEffect, useState } from 'react'

import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { api } from '@/lib/api'

import { formatError } from './format-error'

const PLATE_RE = /^[A-Z]{2}[0-9]{3}[A-Z]{2}$/

export function PlateCard() {
  const queryClient = useQueryClient()
  const me = useQuery({ queryKey: ['me'], queryFn: () => api.getMe() })
  const [plate, setPlate] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [flash, setFlash] = useState<string | null>(null)

  useEffect(() => {
    if (me.data?.plate) setPlate(me.data.plate)
  }, [me.data?.plate])

  const flashMessage = (msg: string) => {
    setFlash(msg)
    window.setTimeout(() => setFlash((m) => (m === msg ? null : m)), 2200)
  }

  const updatePlate = useMutation({
    mutationFn: (next: string) => api.setPlate(next),
    onSuccess: (data) => {
      queryClient.setQueryData(['me'], data)
      queryClient.invalidateQueries({ queryKey: ['me', 'gate-history'] })
      setError(null)
      flashMessage('Plate updated.')
    },
    onError: (err) => setError(formatError(err)),
  })

  const removePlate = useMutation({
    mutationFn: () => api.removePlate(),
    onSuccess: (data) => {
      queryClient.setQueryData(['me'], data)
      queryClient.invalidateQueries({ queryKey: ['me', 'gate-history'] })
      setPlate('')
      setError(null)
      flashMessage('Plate removed.')
    },
    onError: (err) => setError(formatError(err)),
  })

  const submit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    const next = plate.trim().toUpperCase()
    if (!PLATE_RE.test(next)) {
      setError('Format must be AA000AA (Italian plate).')
      return
    }
    updatePlate.mutate(next)
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>License plate</CardTitle>
        <CardDescription>One plate per account. Italian format.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} className="space-y-3">
          <div className="space-y-2">
            <Label htmlFor="plate">Plate</Label>
            <Input
              id="plate"
              value={plate}
              onChange={(e) => setPlate(e.currentTarget.value.toUpperCase())}
              placeholder="AB123CD"
              className="font-mono tracking-widest"
              maxLength={7}
            />
          </div>
          {error ? <p className="text-xs text-red-600">{error}</p> : null}
          {flash ? <p className="text-xs text-emerald-700">{flash}</p> : null}
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Button
                type="submit"
                disabled={
                  updatePlate.isPending || plate.trim().toUpperCase() === (me.data?.plate ?? '')
                }
              >
                {updatePlate.isPending ? 'Saving...' : 'Save'}
              </Button>
              {me.data?.plate ? (
                <span className="text-xs text-zinc-500">
                  Current: <span className="font-mono">{me.data.plate}</span>
                </span>
              ) : null}
            </div>
            {me.data?.plate ? (
              <Button
                variant="destructive"
                size="sm"
                type="button"
                disabled={removePlate.isPending}
                onClick={() => removePlate.mutate()}
              >
                {removePlate.isPending ? 'Removing...' : 'Remove'}
              </Button>
            ) : null}
          </div>
        </form>
      </CardContent>
    </Card>
  )
}
