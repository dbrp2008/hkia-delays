// One card for a number that lands in Hong Kong and carries on. The whole route
// is at the top, and a switch picks which of the two flights is shown under it.
import { firstPartLanded, lateTag } from "@/components/chance"
import { FlightDetails, FlightName, type Flight } from "@/components/flight-card"
import { useLive } from "@/components/live-status"
import { HONG_KONG, Route } from "@/components/route"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import type { Part } from "@/lib/address"

export type Through = {
  cargo: boolean
  flight_no: string
  from: string[] // the cities before Hong Kong, in the order flown
  to: string[] // the cities after it
  arrives: string
  departs: string
  returns: boolean // true if it ends where it started
}

type Props = {
  through: Through
  flights: Flight[] // the arrival, then the departure
  part: Part // chosen by a tap or by the address, "" for neither
  onPart: (part: Part) => void
  onPick: (flight: string) => void
}

export function ThroughCard({ through, flights, part: chosen, onPart, onPick }: Props) {
  const arrival = useLive(through.flight_no, "arrival", through.cargo)
  const departure = useLive(through.flight_no, "departure", through.cargo)
  // Open on the arrival, which is flown first, until it has landed. A choice wins.
  const tags = flights.map((f) => lateTag(f.direction === "arrival" ? arrival : departure, f.direction))
  const landed = firstPartLanded(arrival, departure, through.arrives, through.departs)
  const picked = chosen ? (chosen === "from" ? 0 : 1) : landed ? 1 : 0
  const flight = flights[picked]

  return (
    <Card className="rise">
      <CardContent className="space-y-4">
        <div className="space-y-2">
          <FlightName flight={flight} />
          <p className="text-xs tracking-[0.2em] text-muted-foreground uppercase">
            {through.returns ? "There and back" : "Via Hong Kong"}
            {through.cargo && " · Cargo flight, no passengers"}
          </p>
          <Route stops={[...through.from, HONG_KONG, ...through.to]} />
        </div>

        <FlightDetails flight={flight} onPick={onPick}>
          <p className="text-xs tracking-[0.2em] text-muted-foreground uppercase">Which part are you on?</p>
          <div className="inline-flex flex-wrap gap-1 rounded-xl border border-border bg-muted/50 p-1 dark:bg-black/40">
            {flights.map((part, index) => (
              <Button
                key={part.direction}
                variant="ghost"
                aria-pressed={index === picked}
                className="h-auto min-h-10 shrink text-left whitespace-normal aria-pressed:bg-muted aria-pressed:text-amber-text"
                onClick={() => onPart(part.direction === "arrival" ? "from" : "to")}
              >
                {part.direction === "arrival"
                  ? `From ${through.from.join(", ")} · due ${through.arrives}`
                  : `To ${through.to.join(", ")} · due ${through.departs}`}
                {tags[index] && (
                  <span className="rounded-md border border-late bg-late/10 px-1.5 text-xs font-bold text-late-text uppercase">
                    {tags[index]}
                  </span>
                )}
              </Button>
            ))}
          </div>
          <p className="text-sm text-muted-foreground">
            The two parts have separate delay records. Check with the airline whether passengers stay on the same
            plane.
          </p>
        </FlightDetails>
      </CardContent>
    </Card>
  )
}
