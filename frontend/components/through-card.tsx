// One card for a number that lands in Hong Kong and carries on. The whole route
// is at the top, and a switch picks which of the two flights is shown under it.
import { useState } from "react"

import { FlightDetails, FlightName, type Flight } from "@/components/flight-card"
import { HONG_KONG, Route } from "@/components/route"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"

export type Through = {
  cargo: boolean
  flight_no: string
  from: string[] // the cities before Hong Kong, in the order flown
  to: string[] // the cities after it
  arrives: string
  departs: string
  returns: boolean // true if it ends where it started
}

type Props = { through: Through; flights: Flight[]; onPick: (flight: string) => void }

export function ThroughCard({ through, flights, onPick }: Props) {
  const [picked, setPicked] = useState(0) // the arrival, which is flown first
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

        <div className="space-y-2">
          <p className="text-xs tracking-[0.2em] text-muted-foreground uppercase">Which part are you on?</p>
          <div className="inline-flex flex-wrap gap-1 rounded-xl border border-border bg-muted/50 p-1 dark:bg-black/40">
            {flights.map((part, index) => (
              <Button
                key={part.direction}
                variant="ghost"
                aria-pressed={index === picked}
                className="h-auto min-h-10 text-left whitespace-normal aria-pressed:bg-muted aria-pressed:text-amber-text"
                onClick={() => setPicked(index)}
              >
                {part.direction === "arrival"
                  ? `From ${through.from.join(", ")} · due ${through.arrives}`
                  : `To ${through.to.join(", ")} · due ${through.departs}`}
              </Button>
            ))}
          </div>
          <p className="text-sm text-muted-foreground">
            The two parts have separate delay records. Check with the airline whether passengers stay on the same
            plane.
          </p>
        </div>

        {/* The key starts the live lookups afresh when the other part is picked. */}
        <FlightDetails key={flight.direction} flight={flight} onPick={onPick} />
      </CardContent>
    </Card>
  )
}
