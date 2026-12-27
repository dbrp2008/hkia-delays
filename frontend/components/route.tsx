// The cities a flight calls at, in the order flown, with Hong Kong boxed.
// Across on a wide screen, downwards on a phone.
import { Fragment } from "react"
import { ArrowDown, Plane } from "lucide-react"

export const HONG_KONG = "Hong Kong (HKG)"

export function Route({ stops }: { stops: string[] }) {
  const dashes = <span className="hidden flex-1 border-t-2 border-dashed border-input sm:block" />
  return (
    <div className="flex flex-col items-start gap-1.5 text-lg font-bold sm:flex-row sm:flex-wrap sm:items-center sm:gap-3">
      {stops.map((stop, index) => (
        <Fragment key={index}>
          {index > 0 && (
            <span className="flex items-center gap-2 text-amber-text sm:max-w-36 sm:min-w-9 sm:flex-[1_1_2.25rem]">
              <span className="sr-only">to</span>
              {dashes}
              <Plane aria-hidden className="hidden size-4 rotate-45 sm:block" />
              <ArrowDown aria-hidden className="ml-3 size-5 sm:hidden" />
              {dashes}
            </span>
          )}
          <span className={stop === HONG_KONG ? "rounded-lg border-2 border-amber px-2.5 py-0.5" : ""}>{stop}</span>
        </Fragment>
      ))}
    </div>
  )
}
