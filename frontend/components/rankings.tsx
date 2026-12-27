// The most and least delayed flights, shown as departure boards, with filters.
import { useEffect, useState } from "react"

import { Flaps } from "@/components/flaps"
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
                <Board tone="red" title="Most delayed" rows={data.worst} place={place} sort={choice.sort} onPick={onPick} />
                <Board tone="green" title="Least delayed" rows={data.best} place={place} sort={choice.sort} onPick={onPick} />
              </>
            )}
          </>
        )}
      </div>
    </section>
  )
}

// A delay in as few tiles as will say it: "53.5M", "1H 16M".
function short(minutes: number) {
  if (Number(minutes.toFixed(1)) < 60) return `${minutes.toFixed(1)}M`
  const whole = Math.round(minutes)
  return `${Math.floor(whole / 60)}H ${String(whole % 60).padStart(2, "0")}M`
}

// The delay figures: "tiles" is what the flaps show, "said" is for screen readers.
const FIGURES = {
  late30: {
    heading: "30+ minutes late",
    label: "30+ late",
    tiles: (row: Row) => `${Math.round((row.late30 / row.counted) * 100)}%`,
    said: (row: Row) => `${Math.round((row.late30 / row.counted) * 100)}%`,
  },
  // Used for Least delayed: many flights are never 30+ late, so 30+ can't separate them.
  late15: {
    heading: "15+ minutes late",
    label: "15+ late",
    tiles: (row: Row) => `${((row.late15 / row.counted) * 100).toFixed(1)}%`,
    said: (row: Row) => `${((row.late15 / row.counted) * 100).toFixed(1)}%`,
  },
  average: {
    heading: "Average delay",
    label: "Average",
    tiles: (row: Row) => short(row.average),
    said: (row: Row) => duration(row.average, 1),
  },
}

// Strongest colour for rank 1, getting lighter down the list. Neither end is white.
// Flaps are dark in both themes, so these are too.
const SHADES = {
  red: ["#ff4545", "#ffc4c4"],
  green: ["#22d86e", "#c2f5d8"],
}

// The colour of the letters on a set of flaps.
const ink = (colour: string) => ({ "--flap-ink": colour }) as React.CSSProperties

function shade(tone: keyof typeof SHADES, rank: number, total: number) {
  const [strong, light] = SHADES[tone]
  const towardsLight = total > 1 ? Math.round((rank / (total - 1)) * 100) : 0
  return ink(`color-mix(in srgb, ${light} ${towardsLight}%, ${strong})`)
}

const HEADING = "font-mono text-xs font-bold tracking-[0.15em] text-muted-foreground uppercase"
const PICKABLE = "cursor-pointer text-left focus-visible:outline-2 focus-visible:outline-amber"

type BoardProps = { tone: keyof typeof SHADES; title: string; rows: Row[]; place: string; sort: string; onPick: (flight: string) => void }

// Three big cards for the top three, then the rest as lines, in two columns if there's room.
function Board({ tone, title, rows, place, sort, onPick }: BoardProps) {
  // The big figure is the one the list is sorted by. The other one is shown smaller.
  const main = FIGURES[sort === "average" ? "average" : tone === "green" ? "late15" : "late30"]
  const other = FIGURES[sort === "average" ? "late30" : "average"]
  const said = (row: Row) =>
    `${row.flight_no} ${place.toLowerCase()} ${row.place}. ${main.heading}: ${main.said(row)}. ` +
    `${other.heading}: ${other.said(row)}. ${row.counted} flights.`
  // Lines are padded to the same number of tiles, so that they line up.
  const numberTiles = Math.max(...rows.map((row) => row.flight_no.length))
  const figureTiles = Math.max(...rows.map((row) => main.tiles(row).length))

  return (
    <Card className="rise">
      <CardContent>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
          <h2 className="font-mono text-sm font-bold tracking-[0.25em] text-amber-text uppercase">{title}</h2>
          <span className={HEADING}>{main.heading}</span>
        </div>

        <ol className="grid gap-3.5 @min-[44rem]:grid-cols-3">
          {rows.slice(0, 3).map((row, rank) => (
            <li key={row.flight_no} className="flex min-w-0">
              <button
                type="button"
                data-flip
                aria-label={said(row)}
                onClick={() => onPick(row.flight_no)}
                className={`flex w-full flex-col items-start gap-3 rounded-xl border border-border bg-muted/40 p-4 transition-colors hover:border-amber ${PICKABLE}`}
              >
                <span className={HEADING}>No. {rank + 1}</span>
                <Flaps text={row.flight_no} delay={rank * 200} className="flap-number" style={ink("var(--color-amber)")} />
                <span className="font-mono uppercase">{row.place}</span>
                <Flaps
                  text={main.tiles(row)}
                  delay={rank * 200 + 300}
                  // "1H 16M" needs narrower tiles than "71%" to fit the card.
                  className={main.tiles(row).length > 4 ? "flap-long" : "flap-big"}
                  style={shade(tone, rank, rows.length)}
                />
                <span className="mt-auto flex w-full flex-wrap justify-between gap-2.5 border-t-2 border-dashed border-border pt-3">
                  <span className="flex flex-col items-start gap-1.5">
                    <span className={HEADING}>{other.label}</span>
                    <Flaps text={other.tiles(row)} delay={rank * 200 + 500} className="flap-small" />
                  </span>
                  <span className="flex flex-col items-end gap-1.5">
                    <span className={HEADING}>Flights</span>
                    <Flaps text={String(row.counted)} delay={rank * 200 + 600} className="flap-small" />
                  </span>
                </span>
              </button>
            </li>
          ))}
        </ol>

        <ol start={4} className="mt-3.5 grid gap-x-7 @min-[58rem]:grid-flow-col @min-[58rem]:grid-cols-2 @min-[58rem]:grid-rows-4">
          {rows.slice(3).map((row, index) => (
            <li key={row.flight_no} className="min-w-0 border-t border-border">
              <button
                type="button"
                data-flip
                aria-label={said(row)}
                onClick={() => onPick(row.flight_no)}
                className={`flex w-full flex-wrap items-center gap-x-3 gap-y-1 py-1.5 hover:bg-muted/50 ${PICKABLE}`}
              >
                <span className="w-6 font-mono text-muted-foreground">{index + 4}</span>
                <Flaps text={row.flight_no.padEnd(numberTiles)} delay={500 + index * 70} style={ink("var(--color-amber)")} />
                {/* On a narrow screen the city goes on its own line, under the flaps. */}
                <span className="order-last w-full pl-9 font-mono text-sm uppercase @min-[34rem]:order-none @min-[34rem]:w-auto @min-[34rem]:flex-1 @min-[34rem]:pl-0">
                  {row.place}
                </span>
                <Flaps
                  text={main.tiles(row).padStart(figureTiles)}
                  delay={700 + index * 70}
                  className="ml-auto"
                  style={shade(tone, index + 3, rows.length)}
                />
              </button>
            </li>
          ))}
        </ol>
      </CardContent>
    </Card>
  )
}
