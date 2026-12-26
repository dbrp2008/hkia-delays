// Today's status of the incoming flight. Shows nothing if live status is off.
import { useEffect, useState } from "react"
import { colour, sentence, type Live } from "@/components/live-status"

// departs: this departure's usual time. arrives: the incoming flight's usual time.
export function IncomingToday({ number, departs, arrives }: { number: string; departs: string; arrives: string }) {
  const [live, setLive] = useState<Live | null>(null)

  useEffect(() => {
    const query = new URLSearchParams({ number, direction: "arrival", cargo: "false" })
    fetch(`/api/live?${query}`)
      .then((reply) => (reply.ok ? reply.json() : null))
      .then(setLive)
      .catch(() => setLive(null)) // the Today box already says when the feed is down
  }, [number])

  if (!live) return null

  // A plane that stays overnight arrived the day before a departure that hasn't left yet.
  const day = new Date(`${live.today}T00:00:00Z`)
  if (arrives > departs && live.checked < departs) day.setUTCDate(day.getUTCDate() - 1)
  const wanted = day.toISOString().slice(0, 10)
  const entry = live.flights.find((flight) => flight.date === wanted)

  if (!entry) return null

  return (
    <p className={`font-bold ${colour(entry)}`}>
      {number} on {wanted.slice(8)}/{wanted.slice(5, 7)}: {sentence(entry)}
    </p>
  )
}
