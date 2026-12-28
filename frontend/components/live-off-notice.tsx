// Shown only while live status is switched off, so that a cancelled flight
// showing an ordinary chance isn't taken to mean it is running.
import { useEffect, useState } from "react"

export function LiveOffNotice() {
  const [status, setStatus] = useState<{ live: boolean; reason?: string } | null>(null)

  useEffect(() => {
    fetch("/api/status")
      .then((reply) => (reply.ok ? reply.json() : null))
      .then(setStatus)
      .catch(() => setStatus(null)) // the rest of the page works without it
  }, [])

  if (!status || status.live) return null

  return (
    <div role="alert" className="rise mt-6 rounded-xl border-2 border-late bg-late/10 px-4 py-3">
      <p className="font-bold">Live status is off. Check with your airline for delays and cancellations.</p>
      {status.reason && <p className="mt-1 text-sm">{status.reason}</p>}
    </div>
  )
}
