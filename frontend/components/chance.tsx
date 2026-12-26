// The chance of being 30+ minutes late, updated when today's times say more.
import type { Incoming } from "@/components/incoming-flight"
import { dayName, type Live } from "@/components/live-status"
import { duration } from "@/lib/duration"

type Props = {
  direction: "departure" | "arrival"
  chance: number // from past records alone
  fewRecords: boolean
  incoming: Incoming | null
  live: Live | "failed" | null // this flight
  inbound: Live | "failed" | null // the flight that brings its plane
}

const minutesBetween = (from: string, to: string) => (Date.parse(`${to}Z`) - Date.parse(`${from}Z`)) / 60_000

// Rounded to the nearest 5%: the method isn't precise enough for more.
function about(chance: number) {
  if (chance < 0.05) return "under 5%"
  if (chance > 0.95) return "over 95%"
  return `about ${Math.round(chance * 20) * 5}%`
}

export function Chance({ direction, chance, fewRecords, incoming, live, inbound }: Props) {
  let value = about(chance)
  let note = fewRecords
    ? "An estimate from past flights. This one has few records, so it leans on the airline's."
    : "An estimate from this flight's past record."

  const board = live && live !== "failed" ? live : null
  // The next one that hasn't gone. A silent entry from yesterday is left out.
  const next = board?.flights.find(
    (f) => ["waiting", "expected", "other"].includes(f.state) && !(f.date < board.today && f.state === "waiting"),
  )

  if (board && next) {
    const scheduled = `${next.date}T${next.scheduled}`
    const past = minutesBetween(scheduled, `${board.today}T${board.checked}`)

    if (next.state === "expected" && (next.minutes ?? 0) >= 30) {
      value = "Already delayed"
      note = `${dayName(next.date, board.today)}: the airport now expects it ${duration(next.minutes!)} late, which beats any estimate of ours.`
    } else if (next.state !== "expected" && past >= 30) {
      value = "Already delayed"
      note = `${dayName(next.date, board.today)}: it is ${duration(past)} past its time, and the airport doesn't show it as gone.`
    } else if (incoming && inbound && inbound !== "failed") {
      // A plane that stays overnight arrives the day before it leaves.
      const day = new Date(`${next.date}T00:00:00Z`)
      if (incoming.scheduled > next.scheduled) day.setUTCDate(day.getUTCDate() - 1)
      const arrival = inbound.flights.find((f) => f.date === day.toISOString().slice(0, 10))

      if (arrival?.state === "cancelled") {
        note = `The flight that should bring the plane is listed as cancelled, so expect changes.`
      } else if (arrival && arrival.arrival_minutes !== null) {
        const left = minutesBetween(`${arrival.date}T${arrival.scheduled}`, scheduled) - arrival.arrival_minutes
        const band = incoming.edges.filter((edge) => left >= edge).length
        value = about(incoming.chances[band])
        note =
          (left >= 0
            ? `${dayName(next.date, board.today)}: the incoming flight leaves the plane ${duration(left)} on the ground.`
            : `${dayName(next.date, board.today)}: the incoming flight gets in ${duration(-left)} after this one is due out.`) +
          ` Before today's times it was ${about(chance)}.`
      }
    }
  }

  return (
    <div className="rise rounded-xl border border-border p-4">
      <p className="text-xs tracking-[0.2em] text-muted-foreground uppercase">
        Chance of {direction === "departure" ? "leaving" : "arriving"} 30+ minutes late
      </p>
      <p className="mt-1 text-3xl font-bold text-amber-text">{value}</p>
      <p className="mt-1 text-sm text-muted-foreground">{note}</p>
    </div>
  )
}
