// The arrival that probably brings the plane for a departure, and what that has meant.
import { IncomingToday } from "@/components/incoming-today"
import type { Live } from "@/components/live-status"
import { duration } from "@/lib/duration"

type Count = { late: number; total: number }

export type Incoming = {
  flight_no: string
  place: string
  scheduled: string
  ground_minutes: number
  after_late: Count
  otherwise: Count
  edges: number[] // where the bands of minutes on the ground start
  chances: number[] // the chance of leaving late in each band
}

const times = (count: Count) => `${count.late} of ${count.total} ${count.total === 1 ? "time" : "times"}`

type Props = {
  incoming: Incoming
  departs: string
  onPick: (flight: string) => void
  sameNumber: boolean
  live: Live | "failed" | null // the incoming flight's status
}

export function IncomingFlight({ incoming, departs, onPick, sameNumber, live }: Props) {
  const { after_late, otherwise } = incoming

  return (
    <div className="space-y-2 rounded-xl border border-border p-4">
      <p>
        Likely incoming flight: {sameNumber ? (
          "this flight's first leg"
        ) : (
          <button
          type="button"
          className="cursor-pointer font-mono font-bold text-amber-text underline underline-offset-4"
          onClick={() => onPick(incoming.flight_no)}
        >
          {incoming.flight_no}
        </button>
        )}{" "}
        from{" "}
        {incoming.place}, due {incoming.scheduled}, {duration(incoming.ground_minutes)} before this one.
      </p>
      <IncomingToday number={incoming.flight_no} departs={departs} arrives={incoming.scheduled} live={live} />
      {after_late.total > 0 ? (
        <p className="font-bold">
          When it arrived 30+ minutes late, this flight left 30+ minutes late {times(after_late)}.
        </p>
      ) : (
        <p className="font-bold">It hasn&apos;t arrived 30+ minutes late on the days matched.</p>
      )}
      {otherwise.total > 0 && <p>When it didn&apos;t: {times(otherwise)}.</p>}
      <p className="text-xs text-muted-foreground">
        Worked out from the timetable: the data doesn&apos;t say which plane flies each flight. Delays can have other
        causes.
      </p>
    </div>
  )
}
