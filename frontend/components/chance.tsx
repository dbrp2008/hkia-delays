// The chance of being 30+ minutes late, updated when today's times say more.
import type { Incoming } from "@/components/incoming-flight"
import { dayName, when, type Entry, type Live } from "@/components/live-status"
import type { Position, Track } from "@/components/plane-bar"
import { duration } from "@/lib/duration"

type Props = {
  direction: "departure" | "arrival"
  chance: number // from past records alone
  fewRecords: boolean
  noRecords: boolean // not one past time for this flight
  incoming: Incoming | null
  sameNumber: boolean // the incoming flight is this number's first leg
  live: Live | "failed" | null // this flight
  inbound: Live | "failed" | null // the flight that brings its plane
  airborne: boolean // this flight is in the air, or should be
  position: Position | null // where receivers last saw it
}

const minutesBetween = (from: string, to: string) => (Date.parse(`${to}Z`) - Date.parse(`${from}Z`)) / 60_000

// The next one that hasn't gone. A silent entry from yesterday is left out.
const nextFlight = (board: Live) =>
  board.flights.find(
    (f) => ["waiting", "expected", "other"].includes(f.state) && !(f.date < board.today && f.state === "waiting"),
  )

const GONE = ["departed", "arrived", "landed"]

// True once today's flight has left or landed, so the box is about a later one.
export function todayHasGone(live: Live | "failed" | null) {
  if (!live || live === "failed") return false
  const next = nextFlight(live)
  return (!next || next.date > live.today) && live.flights.some((f) => f.date === live.today && GONE.includes(f.state))
}

// True when all that's listed for today is cancelled, and nothing from before is still to go.
export function cancelledToday(live: Live | "failed" | null) {
  if (!live || live === "failed") return false
  const today = live.flights.filter((f) => f.date === live.today)
  const next = nextFlight(live)
  return today.length > 0 && today.every((f) => f.state === "cancelled") && !(next && next.date <= live.today)
}

// For an arrival the airport hasn't marked as landed, once it is down or should be.
// The airport's feed can be well behind, so its "expected" time may have passed.
export function arrivalNow(live: Live | "failed" | null, direction: string, position: Position | null) {
  if (direction !== "arrival" || !live || live === "failed") return undefined
  const next = nextFlight(live)
  if (!next) return undefined
  // On the ground somewhere else (still to leave, or diverted) is not a landing here.
  if (position?.on_ground) return position.km_left < 10 ? "landed" : undefined
  if (next.state !== "expected" || next.minutes === null) return undefined
  const sinceScheduled = minutesBetween(`${next.date}T${next.scheduled}`, `${live.today}T${live.checked}`)
  if (sinceScheduled - next.minutes < 5) return undefined
  return position && !position.on_ground && position.age_seconds < 90 ? "flying" : "due"
}

// True when the card is partly guesswork, so it's worth sending people to check elsewhere:
// a time has passed with no word from the airport, or the plane should be in the air
// and we can't see it now, or receivers say something the airport hasn't.
export function unsure(live: Live | "failed" | null, track: Track | null) {
  if (!live || live === "failed") return false
  const next = nextFlight(live)
  if (track?.flying) {
    const { position, departed } = track
    if (!departed || !position || position.age_seconds > 90) return true
    if (arrivalNow(live, track.to === "HKG" ? "arrival" : "departure", position)) return true
  }
  if (!next) return false
  const late = next.state === "expected" ? (next.minutes ?? 0) : 0
  return minutesBetween(`${next.date}T${next.scheduled}`, `${live.today}T${live.checked}`) - late >= 5
}

// The airport's time, when the box is built on it: the flight is already 30+ late,
// or it is an arrival in the air or due. The live status box then leaves it out.
export function coveredEntry(
  live: Live | "failed" | null,
  direction: string,
  airborne: boolean,
  position: Position | null,
) {
  if (!live || live === "failed") return undefined
  const next = nextFlight(live)
  if (arrivalNow(live, direction, position)) return next
  if (next?.state !== "expected" || next.minutes === null) return undefined
  return next.minutes >= 30 || (direction === "arrival" && airborne) ? next : undefined
}

// The tag for a part that is cancelled or 30+ minutes late, or null. It is about the next
// flight (the airport says so, or its time has passed), or else today's, now gone.
export function lateTag(live: Live | "failed" | null, direction: string) {
  if (!live || live === "failed") return null
  if (cancelledToday(live)) return "Cancelled"
  const next = nextFlight(live)
  if (next) {
    const late =
      next.state === "expected"
        ? (next.minutes ?? 0)
        : minutesBetween(`${next.date}T${next.scheduled}`, `${live.today}T${live.checked}`)
    return late >= 30 ? "Delayed" : null
  }
  const wasLate = live.flights.some(
    (f) => f.date === live.today && GONE.includes(f.state) && (f.arrival_minutes ?? 0) >= 30,
  )
  return wasLate ? (direction === "departure" ? "Left late" : "Arrived late") : null
}

// For a number that lands and carries on: true once the plane for the next
// departure is in, so the second part is the one still to come.
export function firstPartLanded(
  arrival: Live | "failed" | null,
  departure: Live | "failed" | null,
  arrives: string,
  departs: string,
) {
  if (!arrival || arrival === "failed" || !departure || departure === "failed") return false
  const next = nextFlight(departure)
  // Today's departure has gone and no arrival is still to come: it is the news.
  if (!next) {
    const gone = departure.flights.some((f) => f.date === departure.today && GONE.includes(f.state))
    return gone && !nextFlight(arrival)
  }
  // A plane that stays overnight arrives the day before it leaves.
  const day = new Date(`${next.date}T00:00:00Z`)
  if (arrives > departs) day.setUTCDate(day.getUTCDate() - 1)
  const landing = day.toISOString().slice(0, 10)
  const entry = arrival.flights.find((f) => f.date === landing)
  // An earlier day's arrival can drop off today's board once it is in.
  return entry ? GONE.includes(entry.state) : landing < arrival.today
}

// What the airport says about the incoming flight: "is expected 3 h 4 min late".
function runningBy(arrival: Entry) {
  const minutes = arrival.arrival_minutes!
  const off = minutes >= 5 ? `${duration(minutes)} late` : minutes <= -5 ? `${duration(-minutes)} early` : "on time"
  return `${arrival.state === "expected" ? "is expected" : arrival.state} ${off}`
}

// Rounded to the nearest 5%: the method isn't precise enough for more.
const rounded = (chance: number) => Math.round(chance * 20) / 20

function about(chance: number) {
  if (chance < 0.05) return "Under 5%"
  if (chance > 0.95) return "Over 95%"
  return `About ${Math.round(rounded(chance) * 100)}%`
}

// How loudly to say it. Never tell a passenger to turn up later than usual.
const LEVELS = [
  {
    from: 0.5,
    name: "High chance",
    text: "text-late-text",
    box: "border-2 border-late bg-late/10",
    departure: "Plan for a delay, but still check in at the usual time.",
    arrival: "Expect it to be late. If you're meeting it, check again before setting off.",
  },
  {
    from: 0.2,
    name: "Moderate chance",
    text: "text-amber-text",
    box: "border-amber/70",
    departure: "A delay is quite possible. Keep an eye on the live status.",
    arrival: "A delay is quite possible. Check the live status before setting off.",
  },
  {
    from: 0,
    name: "Low chance",
    text: "text-(--green-strong)",
    box: "border-border",
    departure: "A delay is unlikely, though it can still happen.",
    arrival: "A delay is unlikely, though it can still happen.",
  },
]

export function Chance({ direction, chance, fewRecords, noRecords, incoming, sameNumber, live, inbound, airborne, position }: Props) {
  const departure = direction === "departure"
  let shown = chance // the number the box is about
  let delayed = false // already late, so there is nothing left to estimate
  let expected: Entry | null = null // set when an arrival in the air has a time from the airport
  let note = noRecords
    ? "An estimate from the airline's flights. We have no past times for this one."
    : fewRecords
      ? "An estimate from past flights. This one has few records, so it leans on the airline's."
      : "An estimate from this flight's past record."
  const usualNote = note // says where the number is from, few records or not

  const board = live && live !== "failed" ? live : null
  const next = board ? nextFlight(board) : undefined
  const covered = coveredEntry(live, direction, airborne, position)
  const arriving = arrivalNow(live, direction, position)
  // Said here because the live status box no longer shows this flight.
  const source = board ? `From the airport's feed, as of ${board.as_of} Hong Kong time.` : ""

  if (board && next) {
    const scheduled = `${next.date}T${next.scheduled}`
    const past = minutesBetween(scheduled, `${board.today}T${board.checked}`)

    if (covered && covered.minutes! >= 30) {
      delayed = true
      note = `${dayName(covered.date, board.today)}: now expected ${when(covered)}, ${duration(covered.minutes!)} late (due ${covered.scheduled}). ${source}`
    } else if (next.state !== "expected" && past >= 30) {
      delayed = true
      note = `${dayName(next.date, board.today)}: it is ${duration(past)} past its time, and the airport doesn't show it as ${departure ? "gone" : "landed"}.`
    } else {
      if (incoming && inbound && inbound !== "failed") {
        // A plane that stays overnight arrives the day before it leaves.
        const day = new Date(`${next.date}T00:00:00Z`)
        if (incoming.scheduled > next.scheduled) day.setUTCDate(day.getUTCDate() - 1)
        const arrival = inbound.flights.find((f) => f.date === day.toISOString().slice(0, 10))

        if (arrival?.state === "cancelled") {
          note = `The flight that should bring the plane is listed as cancelled, so expect changes.`
        } else if (arrival && arrival.arrival_minutes !== null) {
          const left = minutesBetween(`${arrival.date}T${arrival.scheduled}`, scheduled) - arrival.arrival_minutes
          const band = incoming.edges.filter((edge) => left >= edge).length
          shown = incoming.chances[band]
          const bringer = sameNumber
            ? "this flight's first leg"
            : `${incoming.flight_no}, which probably brings the plane,`
          note =
            `${dayName(next.date, board.today)}: ${bringer} ${runningBy(arrival)}` +
            (left >= 0
              ? `, leaving ${duration(left)} on the ground.`
              : ` and gets in ${duration(-left)} after this one is due out.`) +
            ` Before today's times it was ${about(chance).toLowerCase()}.`
        }
      }
      // On the ground, times can still slip, so the chance stays until it has taken off.
      expected = covered ?? null
    }
  } else if (board) {
    const today = board.flights.filter((f) => f.date === board.today)
    const basis = noRecords ? "the airline's flights" : "past records"
    if (today.some((f) => GONE.includes(f.state))) {
      note = `Today's flight has already ${departure ? "left" : "landed"}. This is for the next one, from ${basis}.`
    }
  }

  let title = `Chance of ${departure ? "leaving" : "arriving"} 30+ minutes late`
  let level = delayed ? LEVELS[0] : LEVELS.find((l) => rounded(shown) >= l.from)!
  let value = delayed ? "Already delayed" : about(shown)
  let message = delayed ? "Check the new time before you set off." : `${level.name}. ${level[direction]}`

  if (board && expected) {
    const minutes = expected.minutes!
    title = `Arrival outlook · ${dayName(expected.date, board.today)}`
    level = minutes >= 15 ? LEVELS[1] : LEVELS[2]
    value = minutes <= -5 ? "Expected early" : minutes < 5 ? "Expected on time" : `Expected ${minutes} min late`
    message = minutes >= 15 ? "A bit late, but under 30 minutes for now." : "No delay expected right now."
    note = `Now expected ${when(expected)} (due ${expected.scheduled}). ${source} It can still change. Past records alone gave ${about(chance).toLowerCase()} for 30+ minutes late.`
  }

  if (board && next && arriving) {
    const late = next.minutes ?? 0
    const times =
      next.state === "expected" ? `Expected ${when(next)}, due ${next.scheduled}.` : `Due ${next.scheduled}.`
    title = `Arrival · ${dayName(next.date, board.today)}`
    level = late >= 30 ? LEVELS[0] : late >= 15 ? LEVELS[1] : LEVELS[2]
    if (arriving === "landed") {
      value = "Landed"
      message = "Allow time to reach the arrivals hall."
      note = `Receivers see it on the ground in Hong Kong. ${times} ${source}`
    } else {
      value = arriving === "flying" ? "Still in the air" : "Due by now"
      message =
        arriving === "flying"
          ? "Its expected time has passed. Check again shortly."
          : "It has probably landed, but the airport hasn't confirmed it."
      note = `${times} ${source}`
    }
  }

  // For when today's flight is not the one the number is about: said quietly, with no advice.
  const later = (
    <div className="rise rounded-xl border border-border p-4">
      <p className="text-xs tracking-[0.2em] text-muted-foreground uppercase">Next flight, not today&apos;s</p>
      <p className="mt-1 text-lg font-bold">
        {delayed ? (
          <span className={level.text}>Already delayed</span>
        ) : (
          <>
            <span className={level.text}>{about(shown)}</span> chance of {departure ? "leaving" : "arriving"} 30+ minutes
            late
          </>
        )}
      </p>
      <p className="mt-1 text-sm text-muted-foreground">
        {note}
        {note !== usualNote &&
          (noRecords
            ? " We have no past times for it."
            : fewRecords && " It has few records, so this leans on the airline's.")}
      </p>
    </div>
  )

  // Cancelled comes before any number, so nobody skims past it and sets off.
  if (cancelledToday(live)) {
    return (
      <div className="flex flex-col gap-4">
        <div className="rise rounded-xl border-2 border-late bg-late/10 p-4">
          <p className="text-xs tracking-[0.2em] text-muted-foreground uppercase">
            Today&apos;s {departure ? "departure" : "arrival"}
          </p>
          <p className="mt-1 text-4xl font-bold text-late-text sm:text-5xl">Cancelled today</p>
          <p className="mt-1 font-bold">Check with your airline.</p>
          <p className="mt-1 text-sm text-muted-foreground">{source}</p>
        </div>
        {later}
      </div>
    )
  }

  // Today's has gone, so this is about a later flight.
  if (todayHasGone(live) && !delayed && !expected && !arriving) return later

  return (
    <div className={`rise rounded-xl border p-4 ${level.box}`}>
      <p className="text-xs tracking-[0.2em] text-muted-foreground uppercase">{title}</p>
      <p className={`mt-1 text-4xl font-bold sm:text-5xl ${level.text}`}>{value}</p>
      <p className="mt-1 font-bold">{message}</p>
      <p className="mt-1 text-sm text-muted-foreground">{note}</p>
    </div>
  )
}
