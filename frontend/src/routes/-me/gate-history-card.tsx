import { useQuery } from '@tanstack/react-query'

import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Table, TBody, TD, TH, THead, TR } from '@/components/ui/table'
import { api, type GateHistoryEntry } from '@/lib/api'

export function GateHistoryCard() {
  const me = useQuery({ queryKey: ['me'], queryFn: () => api.getMe() })
  const history = useQuery({
    queryKey: ['me', 'gate-history'],
    queryFn: () => api.getGateHistory(),
    enabled: !!me.data?.plate,
  })

  const entries = history.data?.entries ?? []

  return (
    <Card>
      <CardHeader>
        <CardTitle>Gate history</CardTitle>
        <CardDescription>Entry / exit events for your plate.</CardDescription>
      </CardHeader>
      <CardContent className="p-0">
        <Table>
          <THead>
            <TR>
              <TH className="pl-6">Time</TH>
              <TH>Event</TH>
              <TH className="pr-6">Decision</TH>
            </TR>
          </THead>
          <TBody>
            {entries.length === 0 ? (
              <TR>
                <TD className="pl-6 pr-6 text-zinc-500" colSpan={3}>
                  {me.data?.plate ? 'No gate events yet.' : 'Register a plate to see gate history.'}
                </TD>
              </TR>
            ) : (
              entries.map((g, i) => (
                // biome-ignore lint/suspicious/noArrayIndexKey: read-only append-only history; entries never reorder
                <GateHistoryRow key={`${g.timestamp}-${i}`} entry={g} />
              ))
            )}
          </TBody>
        </Table>
      </CardContent>
    </Card>
  )
}

function GateHistoryRow({ entry }: { entry: GateHistoryEntry }) {
  const ts = new Date(entry.timestamp)
  return (
    <TR>
      <TD className="pl-6 font-mono text-xs tabular-nums text-zinc-600">
        {ts.toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })}
      </TD>
      <TD>
        {entry.kind === 'entry' ? (
          <Badge variant="outline">Entry</Badge>
        ) : (
          <Badge variant="secondary">Exit</Badge>
        )}
      </TD>
      <TD className="pr-6">
        {entry.decision ? (
          <span className="font-mono text-xs">{entry.decision}</span>
        ) : (
          <span className="text-zinc-400">-</span>
        )}
      </TD>
    </TR>
  )
}
