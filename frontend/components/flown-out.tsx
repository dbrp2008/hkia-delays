// For a return flight: the flight out that takes its plane, and how late that left.
import { colour, sentence, useLive, type Live } from "@/components/live-status"
import { duration } from "@/lib/duration"

type Count = { late: number; total: number }

export type FlownOut = {
  flight_no: string
  place: string
  checked: boolean // the same aircraft was seen flying both, more than once
  seen: [string, string] | null // the first and last day looked at
  lag: number // days from the day it leaves to the day the plane lands back
  recent: Record<string, { minutes: number | null; cancelled: boolean }> // by date it left
  after_late: Count // the flight out left an hour or more late
  otherwise: Count
}

const times = (count: Count) => `${count.late} of ${count.total} ${count.total === 1 ? "time" : "times"}`

const short = (day: string) => `${day.slice(8)}/${day.slice(5, 7)}`

function addDays(day: string, days: number) {
  const moved = new Date(`${day}T00:00:00Z`)
  moved.setUTCDate(moved.getUTCDate() + days)
  return moved.toISOString().slice(0, 10)
}

// What the flight out did before this flight's next arrival. null if we can't say.
function latest(flown: FlownOut, back: Live | "failed" | null, out: Live | "failed" | null) {
  if (!back || back === "failed") return null
  const landed = back.flights.some((f) => f.date === back.today && (f.state === "arrived" || f.state === "landed"))
  const arrival = landed ? addDays(back.today, 1) : back.today
  const leaves = addDays(arrival, -flown.lag)
  const lead = `For the arrival on ${short(arrival)}: ${flown.flight_no} on ${short(leaves)}`

  if (leaves > back.today) return { text: `${lead} hasn't left yet.`, colour: "" }
  if (leaves === back.today) {
    if (!out || out === "failed") return null
    const entry = out.flights.find((f) => f.date === leaves)
    return entry ? { text: `${lead}. ${sentence(entry)}`, colour: colour(entry) } : null
  }
  // Earlier days come from our own records, which are filled in each morning.
  const record = flown.recent[leaves]
  if (record?.cancelled) return { text: `${lead} was cancelled.`, colour: "text-late-text" }
  if (record?.minutes === null || record === undefined) return null
  const { minutes } = record
  const how = minutes === 0 ? "on time" : `${duration(Math.abs(minutes))} ${minutes < 0 ? "early" : "late"}`
  return { text: `${lead} left ${how}.`, colour: colour({ state: "departed", minutes }) }
}

type Props = { flown: FlownOut; back: Live | "failed" | null; onPick: (flight: string) => void }

export function FlownOutBox({ flown, back, onPick }: Props) {
  const out = useLive(flown.flight_no, "departure", false)
  const now = latest(flown, back, out)
  const { after_late, otherwise } = flown

  return (
    <div className="space-y-2 rounded-xl border border-border p-4">
      <p>
        {flown.checked ? "This plane flies out as " : "This plane likely flies out as "}
        <button
          type="button"
          className="cursor-pointer font-mono font-bold text-amber-text underline underline-offset-4"
          onClick={() => onPick(flown.flight_no)}
        >
          {flown.flight_no}
        </button>{" "}
        to {flown.place}, and comes back as this flight.
      </p>
      {now && <p className={`font-bold ${now.colour}`}>{now.text}</p>}
      {after_late.total > 0 ? (
        <p className="font-bold">
          When {flown.flight_no} left an hour or more late, this flight arrived 30+ minutes late {times(after_late)}.
        </p>
      ) : (
        <p className="font-bold">{flown.flight_no} hasn&apos;t left an hour or more late on the days matched.</p>
      )}
      {otherwise.total > 0 && (
        <p>
          {after_late.total > 0 ? "When it didn't" : "On the other days, this flight arrived 30+ minutes late"}:{" "}
          {times(otherwise)}.
        </p>
      )}
      <p className="text-xs text-muted-foreground">
        {flown.checked && flown.seen
          ? `The same aircraft flew both between ${short(flown.seen[0])} and ${short(flown.seen[1])} (data from adsb.lol). The airline can change this.`
          : "A guess: the airport's data doesn't say which plane flies each flight."}{" "}
        Delays can have other causes.
      </p>
    </div>
  )
}
