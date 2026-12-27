// The most and least delayed flights, with filters.
import { useEffect, useState } from "react"

import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { duration } from "@/lib/duration"

type Row = { flight_no: string; place: string; counted: number; late15: number; late30: number; average: number }
type Reply = { ranked: number; minimum: number; worst: Row[]; best: Row[] }

const CHOICES = {
  direction: [["departure", "Departures"], ["arrival", "Arrivals"]],
  cargo: [["false", "Passenger"], ["true", "Cargo"]],
  sort: [["share", "By late share"], ["average", "By average delay"]],
} as const

type Key = keyof typeof CHOICES

export function Rankings({ onPick }: { onPick: (flight: string) => void }) {
  const [choice, setChoice] = useState<Record<Key, string>>({ direction: "departure", cargo: "false", sort: "share" })
  const [result, setResult] = useState<{ query: string; data: Reply | null } | null>(null)
  const query = new URLSearchParams(choice).toString()

  useEffect(() => {
    let current = true // ignore a slow reply to an earlier choice
    fetch(`/api/rankings?${query}`)
      .then((reply) => (reply.ok ? reply.json() : null))
      .catch(() => null)
      .then((data) => current && setResult({ query, data }))
    return () => {
      current = false
    }
  }, [query])

  const loading = result?.query !== query
  const data = loading ? null : result.data
  const place = choice.direction === "departure" ? "To" : "From"

  return (
    <section className="mt-8 space-y-4">
      <h1 className="text-4xl font-bold">Rankings</h1>
      <div className="flex flex-wrap gap-3">
        {(Object.keys(CHOICES) as Key[]).map((key) => (
          <div key={key} className="flex flex-wrap gap-1 rounded-xl border border-border bg-muted/50 dark:bg-black/40 p-1">
            {CHOICES[key].map(([value, label]) => (
              <Button
                key={value}
                variant="ghost"
                aria-pressed={choice[key] === value}
                className="h-10 aria-pressed:bg-muted aria-pressed:text-amber-text"
                onClick={() => setChoice({ ...choice, [key]: value })}
              >
                {label}
              </Button>
            ))}
          </div>
        ))}
      </div>

      <div aria-live="polite" className="space-y-4">
        {loading && <p className="text-muted-foreground">Ranking the flights...</p>}
        {!loading && !data && <p className="text-late-text">Something went wrong. Try again in a minute.</p>}
        {data && (
          <>
            <p className="text-sm text-muted-foreground">
              {data.ranked} flights have {data.minimum} or more records in the last 3 months. Average delay counts
              early flights as 0 minutes. By late share, Most delayed counts flights 30+ minutes late and Least delayed
              counts 15+. Select a flight to see its record.
            </p>
            {data.ranked > 0 && (
              <>
                <div className="grid items-start gap-4 @min-[72rem]:grid-cols-2">
                  <Table tone="red" title="Most delayed" rows={data.worst} place={place} sort={choice.sort} onPick={onPick} />
                  <Table tone="green" title="Least delayed" rows={data.best} place={place} sort={choice.sort} onPick={onPick} />
                </div>
              </>
            )}
          </>
        )}
      </div>
    </section>
  )
}

// The two delay figures. The one being sorted by is shown first, since people read left to right.
const COLUMNS = {
  share: {
    heading: "30+ late",
    width: "w-19",
    cell: (row: Row) => `${Math.round((row.late30 / row.counted) * 100)}%`,
  },
  // Used for Least delayed: many flights are never 30+ late, so 30+ can't separate them.
  early: {
    heading: "15+ late",
    width: "w-19",
    cell: (row: Row) => `${((row.late15 / row.counted) * 100).toFixed(1)}%`,
  },
  average: {
    heading: "Average",
    width: "w-26",
    cell: (row: Row) => duration(row.average, 1),
  },
}

// Strongest colour for rank 1, getting lighter down the table. Neither end is white.
const SHADES = {
  red: ["var(--red-strong)", "var(--red-light)"],
  green: ["var(--green-strong)", "var(--green-light)"],
}

function shade(tone: keyof typeof SHADES, rank: number, total: number) {
  const [strong, light] = SHADES[tone]
  const towardsLight = total > 1 ? Math.round((rank / (total - 1)) * 100) : 0
  return {
    "--shade": `color-mix(in srgb, ${light} ${towardsLight}%, ${strong})`,
    // Light mode keeps the text strong and fades a soft tint behind it instead.
    "--ink": strong,
    "--tint": `color-mix(in srgb, ${strong} ${Math.round(22 - towardsLight * 0.2)}%, transparent)`,
  } as React.CSSProperties
}

type TableProps = { tone: keyof typeof SHADES; title: string; rows: Row[]; place: string; sort: string; onPick: (flight: string) => void }

function Table({ tone, title, rows, place, sort, onPick }: TableProps) {
  const share = tone === "green" ? COLUMNS.early : COLUMNS.share
  const columns = sort === "average" ? [COLUMNS.average, COLUMNS.share] : [share, COLUMNS.average]

  return (
    <Card className="rise min-w-0">
      <CardContent>
        <h2 className="mb-2 text-xs tracking-[0.2em] text-muted-foreground uppercase">{title}</h2>
        <div className="overflow-x-auto">
          {/* Set widths, so that the two tables line up whatever their city names are. */}
          <table className="w-full min-w-[31rem] table-fixed font-mono text-sm">
            <colgroup>
              <col className="w-21" />
              <col />
              {columns.map((column) => (
                <col key={column.heading} className={column.width} />
              ))}
              <col className="w-17" />
            </colgroup>
            <thead className="text-xs text-muted-foreground">
              <tr>
                <th scope="col" className="py-2 text-left">Flight</th>
                <th scope="col" className="px-2 text-left">{place}</th>
                {columns.map((column) => (
                  <th key={column.heading} scope="col" className="px-2 text-right">
                    {column.heading}
                  </th>
                ))}
                <th scope="col" className="text-right">Flights</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((row, rank) => (
                <tr key={row.flight_no} className="h-11 border-t border-border">
                  <th scope="row" className="py-1 text-left whitespace-nowrap">
                    <button
                      type="button"
                      className="min-h-9 cursor-pointer font-bold text-amber-text underline-offset-4 hover:underline"
                      onClick={() => onPick(row.flight_no)}
                    >
                      {row.flight_no}
                    </button>
                  </th>
                  <td className="px-2 leading-5">{row.place}</td>
                  {columns.map((column, position) => (
                    <td key={column.heading} className="px-2 text-right whitespace-nowrap">
                      {/* Only the figure being sorted by (the first one) is coloured. */}
                      {position === 0 ? (
                        <span className="rank-value" style={shade(tone, rank, rows.length)}>
                          {column.cell(row)}
                        </span>
                      ) : (
                        column.cell(row)
                      )}
                    </td>
                  ))}
                  <td className="text-right">{row.counted}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  )
}
