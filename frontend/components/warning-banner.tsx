// Shown only while the Hong Kong Observatory has a typhoon or storm warning out.
import { useEffect, useState } from "react"

type Warning = { name: string; level: 1 | 2 | 3 }

// Level 1: No. 1, amber rain, thunderstorm. Level 2: No. 3.
// Level 3: No. 8, 9 and 10, red and black rain. The name is always written out,
// so colour is never the only clue.
const colours = { 1: "bg-amber", 2: "bg-strong", 3: "bg-late" }

export function WarningBanner() {
  const [warnings, setWarnings] = useState<Warning[]>([])

  useEffect(() => {
    fetch("/api/warnings")
      .then((reply) => (reply.ok ? reply.json() : null))
      .then((data) => setWarnings(data?.warnings ?? []))
      .catch(() => setWarnings([])) // the rest of the page works without it
  }, [])

  if (warnings.length === 0) return null

  return (
    <div role="alert" className="rise mt-6 space-y-2 text-black">
      {[...warnings]
        .sort((a, b) => b.level - a.level) // most serious first
        .map((warning) => (
          <p key={warning.name} className={`rounded-xl px-4 py-3 font-bold ${colours[warning.level]}`}>
            {warning.name} is in force.
          </p>
        ))}
      <p className="text-sm text-muted-foreground">
        Flights may be delayed or cancelled. Check with your airline. Source: Hong Kong Observatory.
      </p>
    </div>
  )
}
