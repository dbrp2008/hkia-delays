// Where a plane on its way to Hong Kong is now. Shows nothing unless it should be in the air.
import { Plane } from "lucide-react"
import { useEffect, useState } from "react"
import { duration } from "@/lib/duration"

export type Position = {
  progress: number // 0 at the first airport, 1 at the second
  km_left: number
  altitude_ft: number | null
  speed_kmh: number | null
  on_ground: boolean
  source: "adsb.lol" | "adsb.fi"
  age_seconds: number
}

export type Track =
  | { flying: false }
  | { flying: true; departed: boolean; from: string; to: string; position: Position | null }

const OLD = 90 // seconds: after this, say how long ago it was seen
const EVERY = 30_000

// No number means don't ask.
export function useTrack(number: string | undefined, direction: string, cargo: boolean) {
  const [reply, setReply] = useState<{ query: string; track: Track } | null>(null)
  const query = number ? new URLSearchParams({ number, direction, cargo: String(cargo) }).toString() : ""

  useEffect(() => {
    if (!query) return
    let timer: ReturnType<typeof setTimeout>
    let stopped = false

    async function ask(first: boolean) {
      // Keep asking while it flies, but not from a tab nobody is looking at.
      if (first || !document.hidden) {
        try {
          const answer = await fetch(`/api/position?${query}`)
          if (answer.status === 404) return // switched off
          if (answer.ok) {
            const track: Track = await answer.json()
            if (stopped) return
            setReply({ query, track })
            if (!track.flying) return
          }
        } catch {
          // try again next time
        }
      }
      if (!stopped) timer = setTimeout(() => ask(false), EVERY)
    }

    ask(true)
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [query])

  return reply && reply.query === query ? reply.track : null
}

function Source({ name }: { name: "adsb.lol" | "adsb.fi" }) {
  return (
    <a className="underline underline-offset-4" href={`https://${name}`} target="_blank" rel="noreferrer">
      {name}
    </a>
  )
}

type Props = {
  track: Track | null
  due: boolean // its arrival time has passed, so an unseen plane has probably landed
  title?: string
  note?: string
}

export function PlaneBar({ track, due, title = "Where the plane is", note }: Props) {
  if (!track?.flying || (due && !track.position)) return null

  // A departure only appears here if it is seen flying but not marked as gone.
  if (!track.departed) {
    return (
      <p className="rise rounded-xl border border-border p-4 font-bold">
        Receivers show this flight in the air, although the airport hasn&apos;t marked it as departed.
      </p>
    )
  }

  const { position, from, to } = track
  const old = position !== null && position.age_seconds > OLD
  const at = position ? position.progress * 100 : 0

  return (
    <div className="rise space-y-3 rounded-xl border border-border p-4">
      <p className="text-xs tracking-[0.2em] text-muted-foreground uppercase">{title}</p>
      {note && <p className="text-sm">{note}</p>}

      <div className="flex items-center gap-4 font-mono font-bold">
        <span>{from}</span>
        <div className="relative mx-2 h-1 flex-1 rounded bg-muted-foreground/30">
          {position && (
            <>
              <div className="h-1 rounded bg-amber transition-all duration-1000" style={{ width: `${at}%` }} />
              <Plane
                aria-hidden
                className={`absolute top-1/2 size-6 -translate-1/2 rotate-45 fill-current text-amber-text transition-all duration-1000 ${old ? "opacity-50" : ""}`}
                style={{ left: `${at}%` }}
              />
            </>
          )}
        </div>
        <span>{to}</span>
      </div>

      {position ? (
        <>
          <p className="font-bold">
            {position.on_ground
              ? "On the ground"
              : `${position.km_left.toLocaleString("en-GB")} km to go`}
            {!position.on_ground && position.altitude_ft !== null && ` · ${position.altitude_ft.toLocaleString("en-GB")} ft`}
            {!position.on_ground && position.speed_kmh !== null && ` · ${position.speed_kmh} km/h`}
          </p>
          <p className="text-sm text-muted-foreground">
            {old && `Last seen ${duration(Math.round(position.age_seconds / 60))} ago. It may be out of range. `}
            Position from <Source name={position.source} />, a network of volunteers&apos; receivers.
          </p>
        </>
      ) : (
        <p className="text-sm text-muted-foreground">
          It should be on its way, but no receiver can see it right now. That is common over oceans. Checked{" "}
          <Source name="adsb.lol" /> and <Source name="adsb.fi" />.
        </p>
      )}
    </div>
  )
}
