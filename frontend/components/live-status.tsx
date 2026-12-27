// Today's status from the airport's live feed. Shows nothing if it is switched off.
import { useEffect, useState } from "react"
import { duration } from "@/lib/duration"

export type Entry = {
  date: string
  scheduled: string
  state: "departed" | "arrived" | "landed" | "expected" | "cancelled" | "waiting" | "other"
  time: string | null
  minutes: number | null
  status: string
  arrival_minutes: number | null // as minutes, but also set once a flight has landed
  callsign: string // what the plane transmits, such as "CPA234"; may be empty
}

// checked: when we asked. as_of: how recent the airport's reply was.
export type Live = { today: string; checked: string; as_of: string; flights: Entry[] }

function late(minutes: number | null) {
  if (minutes === null) return ""
  if (minutes === 0) return ", on time"
  return minutes < 0 ? `, ${duration(-minutes)} early` : `, ${duration(minutes)} late`
}

// The airport adds "(DD/MM/YYYY)" when a time falls on a different day, so say so.
export function when(entry: Entry) {
  const other = entry.status.match(/\((\d\d\/\d\d)\/\d{4}\)/)
  return other ? `${entry.time} on ${other[1]}` : entry.time
}

export // "Yesterday · 26/12", so two days' flights can't be mistaken for each other.
function dayName(date: string, today: string) {
  const days = Math.round((Date.parse(date) - Date.parse(today)) / 86_400_000)
  const short = `${date.slice(8)}/${date.slice(5, 7)}`
  const word = days === 0 ? "Today" : days === -1 ? "Yesterday" : days === 1 ? "Tomorrow" : null
  return word ? `${word} · ${short}` : short
}

export function sentence(entry: Entry) {
  switch (entry.state) {
    case "departed":
      return `Departed ${when(entry)}${late(entry.minutes)}`
    case "arrived":
      return `Arrived at the gate ${when(entry)}${late(entry.minutes)}`
    case "expected":
      return `Now expected ${when(entry)}${late(entry.minutes)}`
    case "landed":
      return `Landed ${when(entry)}, not at the gate yet`
    case "cancelled":
      return "Cancelled"
    case "waiting":
      return `Scheduled ${entry.scheduled}. The airport hasn't posted any change.`
    default:
      return entry.status
  }
}

export function colour(entry: Pick<Entry, "state" | "minutes">) {
  if (entry.state === "cancelled" || (entry.minutes ?? 0) >= 30) return "text-late-text"
  if (entry.minutes === null) return "" // nothing to judge yet, so not green
  return entry.minutes >= 15 ? "text-amber-text" : "text-(--green-strong)"
}

// null while loading or if live status is switched off. No number means don't ask.
export function useLive(number: string | undefined, direction: string, cargo: boolean) {
  const [reply, setReply] = useState<{ query: string; live: Live | "failed" } | null>(null)
  const query = number ? new URLSearchParams({ number, direction, cargo: String(cargo) }).toString() : ""

  useEffect(() => {
    if (!query) return
    fetch(`/api/live?${query}`)
      .then(async (answer) => {
        if (answer.ok) setReply({ query, live: await answer.json() })
        else if (answer.status !== 404) setReply({ query, live: "failed" }) // 404 means switched off
      })
      .catch(() => setReply({ query, live: "failed" }))
  }, [query])

  // An answer for a flight searched earlier must not be shown for this one.
  return reply && reply.query === query ? reply.live : null
}

// covered: an entry the box above already shows, so it isn't repeated here.
export function LiveStatus({ live, covered }: { live: Live | "failed" | null; covered?: Entry }) {
  if (live === null) return null
  const entries = live === "failed" ? [] : live.flights.filter((entry) => entry !== covered)
  if (covered && entries.length === 0) return null

  return (
    <div className="rise rounded-xl border border-border bg-muted/50 dark:bg-black/40 p-4">
      <p className="flex items-center gap-2 text-xs tracking-[0.2em] text-muted-foreground uppercase">
        <span className="size-2 animate-pulse rounded-full bg-late motion-reduce:animate-none" />
        Live status
      </p>
      {live === "failed" ? (
        <p className="mt-2">Live status is unavailable right now.</p>
      ) : (
        <>
          {live.flights.length === 0 && <p className="mt-2">Not on today&apos;s board.</p>}
          {entries.map((entry, index) => (
            <div key={`${entry.date}-${entry.scheduled}-${index}`} className="mt-3">
              <p className="text-sm text-muted-foreground">
                {dayName(entry.date, live.today)}, due {entry.scheduled}
              </p>
              <p className={`text-xl font-bold ${colour(entry)}`}>{sentence(entry)}</p>
            </div>
          ))}
          <p className="mt-2 text-sm text-muted-foreground">
            From the airport&apos;s feed, as of {live.as_of} Hong Kong time. May be wrong or delayed.
          </p>
        </>
      )}
    </div>
  )
}
