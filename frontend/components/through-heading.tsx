// Shown above the two records of a flight that carries on under the same number.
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

export function ThroughHeading({ through }: { through: Through }) {
  return (
    <Card className="rise">
      <CardContent className="space-y-1">
        <p className="text-xs tracking-[0.2em] text-muted-foreground uppercase">
          {through.returns ? "There and back" : "Via Hong Kong"}
          {through.cargo ? " · Cargo" : ""}
        </p>
        <p className="text-xl font-bold">
          <span className="mr-2 font-mono text-amber-text">{through.flight_no}</span>
          {[...through.from, "Hong Kong", ...through.to].join(" → ")}
        </p>
        <p className="text-sm text-muted-foreground">
          Due in {through.arrives}, due out {through.departs}. The two legs have separate delay records, shown below. Check
          with the airline whether passengers stay on the same plane.
        </p>
      </CardContent>
    </Card>
  )
}
