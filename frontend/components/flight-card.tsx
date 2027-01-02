// Everything shown for one flight in one direction.
// On a wide screen it is laid out in full-width rows. Boxes that share a row are
// stretched to the same height, so no corner is left bare, whatever a flight has.
import { arrivalNow, cancelledToday, Chance, coveredEntry, todayHasGone, unsure } from "@/components/chance"
import { FlownOutBox, type FlownOut } from "@/components/flown-out"
import { IncomingFlight, type Incoming } from "@/components/incoming-flight"
import { LiveStatus, useLive } from "@/components/live-status"
import { PlaneBar, useTrack } from "@/components/plane-bar"
import { HONG_KONG, Route } from "@/components/route"
import { Stat } from "@/components/stat"
import { Card, CardContent } from "@/components/ui/card"
import { duration } from "@/lib/duration"

type Recent = { date: string; minutes: number }

export type Flight = {
  direction: "departure" | "arrival"
  cargo: boolean
  flight_no: string
  stops: string[] // the other cities, in the order flown
  scheduled: string
  stats: {
    counted: number
    cancelled: number
    late15: number
    late30: number
    median: number | null
    recent: Recent[]
  }
  airline: { code: string; name?: string; counted: number; late30: number } | null
  incoming: Incoming | null
  flown_out: FlownOut | null // for returns of Hong Kong airlines
  chance: number // of being 30+ minutes late, going by past records
  redirected_from?: string // the codeshare number that was typed
}

const percent = (part: number, whole: number) => (whole ? `${Math.round((part / whole) * 100)}%` : "-")

const colour = (minutes: number) => (minutes >= 30 ? "bg-late" : minutes >= 15 ? "bg-amber" : "bg-ontime")

function typical(minutes: number | null) {
  if (minutes === null) return "-"
  if (minutes < 0) return `${duration(-minutes)} early`
  return `${duration(minutes)} late`
}

type Props = { flight: Flight; onPick: (flight: string) => void }

export function FlightName({ flight }: { flight: Flight }) {
  return (
    <div>
      <p className="font-mono text-4xl font-bold text-amber-text">{flight.flight_no}</p>
      {flight.redirected_from && (
        <p className="text-sm text-muted-foreground">
          {flight.redirected_from} is a codeshare on {flight.flight_no}.
        </p>
      )}
    </div>
  )
}

export function FlightCard({ flight, onPick }: Props) {
  const departure = flight.direction === "departure"
  return (
    <Card className="rise">
      <CardContent className="space-y-4">
        <FlightDetails flight={flight} onPick={onPick}>
          <FlightName flight={flight} />
          <p className="text-xs tracking-[0.2em] text-muted-foreground uppercase">
            {departure ? "Leaving" : "Arriving in"} Hong Kong
            {flight.cargo && " · Cargo flight, no passengers"}
          </p>
          <Route stops={departure ? [HONG_KONG, ...flight.stops] : [...flight.stops, HONG_KONG]} />
          <p className="text-muted-foreground">
            {/* With no records at all, the time is from today's board. */}
            {flight.stats.counted + flight.stats.cancelled ? "Latest scheduled" : "Scheduled"} {flight.direction}{" "}
            {flight.scheduled}.
          </p>
        </FlightDetails>
      </CardContent>
    </Card>
  )
}

// "children" is whatever heads the left column.
export function FlightDetails({ flight, onPick, children }: Props & { children: React.ReactNode }) {
  const { stats, airline } = flight
  const departure = flight.direction === "departure"
  const live = useLive(flight.flight_no, flight.direction, flight.cargo)
  const inbound = useLive(flight.incoming?.flight_no, "arrival", false)
  const track = useTrack(flight.flight_no, flight.direction, flight.cargo)
  // In the air, or should be. A plane seen on the ground at the far end hasn't left yet.
  const airborne =
    track?.flying === true && !(track.position?.on_ground && track.position.progress < 0.5)
  const position = track?.flying ? track.position : null
  // For a departure, the plane worth following is the one coming in to fly it.
  const incomingTrack = useTrack(flight.incoming?.flight_no, "arrival", false)
  const incomingPosition = incomingTrack?.flying ? incomingTrack.position : null
  // Once today's departure has gone or is cancelled, only a plane that comes in the night before still matters.
  const over = todayHasGone(live) || cancelledToday(live)
  const showIncoming = flight.incoming && (!over || flight.incoming.scheduled > flight.scheduled)
  // Only known for flights on today's board.
  const callsign = live && live !== "failed" ? live.flights.find((f) => f.callsign)?.callsign : undefined
  const verb = departure ? "Left" : "Arrived"
  // One scale for the whole chart: late bars go up from zero, early bars go down.
  // The top is at least 30 minutes, so tiny delays don't look dramatic.
  const highest = Math.max(30, ...stats.recent.map((r) => r.minutes))
  const earliest = Math.max(0, ...stats.recent.map((r) => -r.minutes))
  const pixelsPerMinute = 110 / (highest + earliest)
  // Only as tall as the longest delay needs; 20px leaves room for the number.
  const above = Math.max(0, ...stats.recent.map((r) => r.minutes)) * pixelsPerMinute + 20
  const below = earliest ? earliest * pixelsPerMinute + 20 : 0

  const outlook = (
    <Chance
      direction={flight.direction}
      chance={flight.chance}
      fewRecords={airline !== null}
      noRecords={stats.counted === 0}
      incoming={flight.incoming}
      sameNumber={flight.incoming?.flight_no === flight.flight_no}
      live={live}
      inbound={inbound}
      airborne={airborne}
      position={position}
    />
  )
  // Today's news. The answer comes first on a phone, unless today's flight has gone
  // and it is about a later one. Left empty, this takes no room in its row.
  const today = (
    <div
      className={`flex min-w-0 flex-col gap-4 empty:hidden @5xl:flex-1 [&>*:last-child]:flex-1 ${todayHasGone(live) ? "-order-1" : ""}`}
    >
      <LiveStatus live={live} covered={coveredEntry(live, flight.direction, airborne, position)} />
      <PlaneBar track={track} due={arrivalNow(live, flight.direction, position) === "due"} />
      {showIncoming && (
        <PlaneBar
          track={incomingTrack}
          due={arrivalNow(inbound, "arrival", incomingPosition) === "due"}
          title="Where your plane is"
          note={`This is ${flight.incoming!.flight_no}, the likely incoming flight.`}
        />
      )}
      {callsign && unsure(live, track) && (
        <p className="text-sm text-muted-foreground">
          Need to be sure?{" "}
          <a
            className="font-bold text-foreground underline underline-offset-4"
            href={`https://www.flightaware.com/live/flight/${callsign}`}
            target="_blank"
            rel="noreferrer"
          >
            Check {flight.flight_no} on FlightAware
          </a>
          , a separate flight tracker.
        </p>
      )}
    </div>
  )

  return (
    <div className="flex flex-col gap-4">
      {/* "contents" on a phone: the rows dissolve into one column, in this order. */}
      <div className="contents @5xl:flex @5xl:gap-6">
        <div className="-order-2 min-w-0 space-y-2 @5xl:flex-1">{children}</div>
        <div className="min-w-0 @5xl:flex-1 [&>*]:h-full">{outlook}</div>
      </div>

      <div className="contents @5xl:flex @5xl:gap-6">
        {today}
        {(flight.flown_out || flight.incoming) && (
          <div className="flex min-w-0 flex-col @5xl:flex-1 [&>*]:flex-1">
            {flight.flown_out && <FlownOutBox flown={flight.flown_out} back={live} onPick={onPick} />}
            {flight.incoming && (
              <IncomingFlight
                incoming={flight.incoming}
                departs={flight.scheduled}
                onPick={onPick}
                sameNumber={flight.incoming.flight_no === flight.flight_no}
                live={inbound}
              />
            )}
          </div>
        )}
      </div>

      {/* The record */}
      {airline ? (
        <div className="space-y-2">
          <p className="text-lg font-bold">
            {stats.counted === 0
              ? "No past times for this flight yet."
              : `Only ${stats.counted} ${stats.counted === 1 ? "record" : "records"}, too few to judge this flight.`}
          </p>
          {airline.counted > 0 && (
            <>
              <p>
                {/* Without a name, the two letters on the ticket ("UA"), not the three in the data. */}
                For comparison, all {airline.name ?? flight.flight_no.split(" ")[0]}{" "}
                {flight.cargo ? "cargo" : "passenger"}{" "}
                {flight.direction}s were 30+ minutes late on {airline.late30} of {airline.counted} flights (
                {percent(airline.late30, airline.counted)}).
              </p>
              <p className="text-sm text-muted-foreground">This is the airline&apos;s figure, not this flight&apos;s.</p>
            </>
          )}
        </div>
      ) : (
        <>
          <p className="text-lg font-bold">
            {verb} 30+ minutes late on{" "}
            <span className="text-amber-text">
              {stats.late30} of its last {stats.counted}
            </span>{" "}
            flights.
          </p>
          {/* The third box is a little wider, so "13 min late" stays on one line. */}
          <div className="grid gap-3 min-[20rem]:grid-cols-2 sm:grid-cols-[1fr_1fr_1.25fr_1fr]">
            <Stat label={`15+ min late (${stats.late15} of ${stats.counted})`}>
              {percent(stats.late15, stats.counted)}
            </Stat>
            <Stat label={`30+ min late (${stats.late30} of ${stats.counted})`}>
              {percent(stats.late30, stats.counted)}
            </Stat>
            <Stat label="typical (median)">
              <span className="text-xl">{typical(stats.median)}</span>
            </Stat>
            <Stat label="cancelled, not counted above">{stats.cancelled}</Stat>
          </div>
        </>
      )}

      {airline && stats.cancelled > 0 && (
        <p>Listed as cancelled {stats.cancelled === 1 ? "once" : `${stats.cancelled} times`}.</p>
      )}

      {stats.recent.length > 0 && (
        <div>
          <p className="mb-2 text-xs tracking-[0.2em] text-muted-foreground uppercase">
            Minutes late, last {stats.recent.length} {flight.direction}s
          </p>
          {/* If 14 days don't fit, this scrolls. "reverse" makes it start at the newest. */}
          <div className="flex flex-row-reverse overflow-x-auto">
            <ol className="flex grow gap-1">
              {stats.recent.map((r, index) => {
                const early = r.minutes < 0
                const bar = (
                  <span
                    className={`${early ? "grow-down rounded-b" : "grow-up rounded-t"} ${colour(r.minutes)}`}
                    style={{
                      height: Math.max(3, Math.abs(r.minutes) * pixelsPerMinute),
                      animationDelay: `${index * 50}ms`,
                    }}
                  />
                )
                return (
                  <li
                    key={index}
                    className="flex flex-1 flex-col text-center font-mono text-xs"
                    aria-label={`${r.date}: ${early ? `${-r.minutes} minutes early` : `${r.minutes} minutes late`}`}
                  >
                    <div className="flex flex-col justify-end border-b border-muted-foreground" style={{ height: above }}>
                      {!early && <span className="mb-1">{r.minutes}</span>}
                      {!early && bar}
                    </div>
                    <div className="flex flex-col" style={{ height: below }}>
                      {early && bar}
                      {early && <span className="mt-1">{r.minutes}</span>}
                    </div>
                    <span className="mt-1 border-t border-border pt-1 text-muted-foreground">
                      {Number(r.date.slice(8))}
                    </span>
                  </li>
                )
              })}
            </ol>
          </div>
          <p className="mt-2 text-sm text-muted-foreground">
            Above the line is late, below it is early. The bottom row is the day of the month. Green: under 15 min. Amber: 15
            to 29. Red: 30 or more.
            {departure && ' "Departure time" may mean leaving the gate or taking off.'}
          </p>
        </div>
      )}
    </div>
  )
}
