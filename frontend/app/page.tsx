"use client"

import { useEffect, useRef, useState } from "react"

import { Flaps, useIdleFlips } from "@/components/flaps"
import { FlightCard, type Flight } from "@/components/flight-card"
import { FlightSearch, matches, useNumbers } from "@/components/flight-search"
import { LiveOffNotice } from "@/components/live-off-notice"
import { Rankings } from "@/components/rankings"
import { ThemeToggle } from "@/components/theme-toggle"
import { ThroughCard, type Through } from "@/components/through-card"
import { Stat } from "@/components/stat"
import { WarningBanner } from "@/components/warning-banner"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { compact, flightAddress, go, readAddress, type Part, type View } from "@/lib/address"

type Summary = { date: string; counted: number; late15: number; late30: number; cancelled: number; pending: number }

type Search =
  | { state: "idle" }
  | { state: "loading" }
  | { state: "found"; flights: Flight[]; through: Through[] }
  | { state: "not_found"; typed: string; suggestions: { number: string; place: string }[] }
  | { state: "format"; typed: string }
  | { state: "error" }

const percent = (part: number, whole: number) => (whole ? `${Math.round((part / whole) * 100)}%` : "-")

export default function Page() {
  const [view, setView] = useState<View>("search")
  const [text, setText] = useState("")
  const [search, setSearch] = useState<Search>({ state: "idle" })
  const [summary, setSummary] = useState<Summary | null>(null)
  const [known, loadNumbers] = useNumbers() // for suggestions
  useIdleFlips()
  const latest = useRef(0) // so a slow reply can't replace a newer search
  const shown = useRef("") // the flight on the search tab, "" if there is none
  const [part, setPart] = useState<Part>("") // of a stopover flight, "" until one is chosen

  useEffect(() => {
    fetch("/api/summary")
      .then((reply) => (reply.ok ? reply.json() : null))
      .then(setSummary)
      .catch(() => setSummary(null)) // the search still works without it
  }, [])

  // The browser tab names what is on screen.
  const onScreen = search.state === "found" ? search.flights[0].flight_no : ""
  useEffect(() => {
    const what = view === "rankings" ? "Rankings" : onScreen
    document.title = what ? `${what} · HKG Delay Board` : "HKG Delay Board"
  }, [view, onScreen])

  // fromAddress: the address asked for this search, so it is tidied, not added to.
  async function lookUp(typed: string, asked: Part = "", fromAddress = false) {
    if (!typed.trim()) return
    const number = compact(typed)
    const address = flightAddress(number, asked)
    if (fromAddress) window.history.replaceState(null, "", address)
    else go(address)
    shown.current = number
    setPart(asked)
    const mine = ++latest.current
    setSearch({ state: "loading" })
    try {
      const reply = await fetch(`/api/flight?number=${encodeURIComponent(typed)}`)
      const data = await reply.json()
      if (mine !== latest.current) return
      if (reply.ok) {
        // Show the server's form of the number: "CPA520" becomes "CX520".
        shown.current = data.number
        const kept = data.through.length ? asked : "" // only a stopover flight has parts
        setPart(kept)
        if (window.location.pathname === address) {
          window.history.replaceState(null, "", flightAddress(data.number, kept))
        }
        setSearch({ state: "found", flights: data.results, through: data.through })
      } else if (reply.status === 404) setSearch({ state: "not_found", typed, suggestions: data.suggestions })
      else if (reply.status === 400) {
        loadNumbers() // to offer the flights it could be the start of
        setSearch({ state: "format", typed })
      } else setSearch({ state: "error" })
    } catch {
      if (mine === latest.current) setSearch({ state: "error" })
    }
  }

  // Used when a flight is picked from the rankings or from another flight's result.
  function open(flight: string) {
    setView("search")
    setText(flight)
    lookUp(flight)
    window.scrollTo(0, 0)
  }

  // Put on screen what the address asks for: on arrival, and on Back or Forward.
  function showAddress() {
    const { view, flight, part } = readAddress(window.location.pathname)
    setView(view)
    if (view === "rankings") return
    setPart(part)
    if (flight && flight === shown.current) return // already loaded
    setText(flight)
    if (flight) lookUp(flight, part, true)
    else {
      latest.current++
      shown.current = ""
      setSearch({ state: "idle" })
    }
  }

  useEffect(() => {
    // Next.js starts watching the address after this runs, so wait a moment.
    const first = setTimeout(showAddress)
    window.addEventListener("popstate", showAddress)
    return () => {
      clearTimeout(first)
      window.removeEventListener("popstate", showAddress)
    }
    // Once only: showAddress uses nothing that changes between renders but refs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  function showTab(name: View) {
    go(name === "rankings" ? "/rankings" : flightAddress(shown.current, part))
    setView(name)
  }

  // Choosing a part is not a new page, so Back doesn't step through the choices.
  function pickPart(chosen: Part) {
    setPart(chosen)
    window.history.replaceState(null, "", flightAddress(shown.current, chosen))
  }

  return (
    // 80% of the screen on a big one, all of it on a small one. Text sizes don't change.
    <main className="@container mx-auto w-[max(calc(80vw+2.5rem),48rem)] max-w-full px-5 py-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="font-mono text-sm font-bold tracking-[0.2em]">
          <span className="mr-2 rounded bg-amber px-2 py-1 text-black">HKG</span>DELAY BOARD
        </div>
        <nav className="flex flex-wrap gap-1">
          {(["search", "rankings"] as const).map((name) => (
            <Button
              key={name}
              variant="ghost"
              aria-current={view === name ? "page" : undefined}
              className="h-10 capitalize aria-[current=page]:bg-muted aria-[current=page]:text-amber-text"
              onClick={() => showTab(name)}
            >
              {name}
            </Button>
          ))}
          <ThemeToggle />
        </nav>
      </div>

      <WarningBanner />

      {view === "rankings" && (
        <Rankings onPick={open} />
      )}

      <div hidden={view !== "search"}>
      <h1 className="mt-10 text-4xl leading-tight font-bold sm:text-6xl">
        Will my flight <span className="whitespace-nowrap text-amber-text">be delayed?</span>
      </h1>
      <p className="mt-2 text-muted-foreground">
        See the chance, based on 3 months of flights to and from Hong Kong.
      </p>

      <form
        className="mt-6 flex flex-wrap gap-3"
        onSubmit={(event) => {
          event.preventDefault()
          lookUp(text)
        }}
      >
        <FlightSearch
          value={text}
          known={known}
          onFocus={loadNumbers}
          onChange={setText}
          onPick={(number) => {
            setText(number)
            lookUp(number)
          }}
        />
        <Button type="submit" className="h-14 bg-amber px-8 text-base font-bold text-black hover:bg-amber/90">
          Check flight
        </Button>
      </form>

      {/* Next to the results, where it will be read. */}
      <LiveOffNotice />

      <div aria-live="polite" className="mt-6 space-y-4">
        {search.state === "loading" && <p className="text-muted-foreground">Checking the board...</p>}
        {search.state === "error" && <p className="text-late-text">Something went wrong. Try again in a minute.</p>}
        {search.state === "format" && (
          <div className="space-y-3">
            <p>&quot;{search.typed}&quot; isn&apos;t a flight number. Type an airline code and numbers, such as EK 383.</p>
            {matches(search.typed, known).map(([number, place]) => (
              <Button
                key={number}
                variant="outline"
                className="mr-2 h-auto min-h-10 whitespace-normal"
                onClick={() => {
                  setText(number)
                  lookUp(number)
                }}
              >
                <span className="font-mono font-bold text-amber-text">{number}</span>
                {place}
              </Button>
            ))}
          </div>
        )}
        {search.state === "not_found" && (
          <Card className="rise">
            <CardContent className="space-y-3">
              <p className="text-xl font-bold">No record of {search.typed.toUpperCase()}</p>
              <p>We haven&apos;t seen it at HKG in the last 3 months. Check the number on your booking.</p>
              {search.suggestions.length > 0 && (
                <div className="space-y-2">
                  <p className="text-muted-foreground">Did you mean one of these?</p>
                  {search.suggestions.map((offer) => (
                    <Button
                      key={offer.number}
                      variant="outline"
                      className="mr-2 h-auto min-h-10 whitespace-normal"
                      onClick={() => {
                        setText(offer.number)
                        lookUp(offer.number)
                      }}
                    >
                      <span className="font-mono font-bold text-amber-text">{offer.number}</span>
                      {offer.place}
                    </Button>
                  ))}
                </div>
              )}
            </CardContent>
          </Card>
        )}
        {search.state === "found" &&
          search.through.map((through) => (
            <ThroughCard
              key={`${through.cargo}-${through.flight_no}`}
              through={through}
              flights={search.flights.filter((flight) => flight.cargo === through.cargo)}
              part={part}
              onPart={pickPart}
              onPick={open}
            />
          ))}
        {search.state === "found" &&
          search.flights
            .filter((flight) => !search.through.some((through) => through.cargo === flight.cargo))
            .map((flight) => (
              <FlightCard key={`${flight.direction}-${flight.cargo}-${flight.flight_no}`} flight={flight} onPick={open} />
            ))}
      </div>

      {summary && (
        <Card className="mt-8">
          <CardContent>
            <h2 className="mb-4 text-xs tracking-[0.2em] text-muted-foreground uppercase">
              Passenger departures on {summary.date}
            </h2>
            {summary.pending > 0 && (
              <p className="mb-3 text-sm text-amber-text">
                Still updating: {summary.pending} {summary.pending === 1 ? "flight has" : "flights have"} no final time
                yet, so late ones may be missing.
              </p>
            )}
            <div className="grid gap-3 min-[20rem]:grid-cols-2 sm:grid-cols-4">
              {[
                ["flights counted", String(summary.counted)],
                ["15+ minutes late", percent(summary.late15, summary.counted)],
                ["30+ minutes late", percent(summary.late30, summary.counted)],
                ["cancelled", String(summary.cancelled)],
              ].map(([label, figure], index) => (
                <div key={label} data-flip>
                  <Stat label={label}>
                    <Flaps text={figure} delay={index * 150} className="flap-figure" />
                  </Stat>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}

      </div>

      <footer className="mt-10 text-xs text-muted-foreground">
        Flight data: Airport Authority Hong Kong via{" "}
        <a className="underline" href="https://data.gov.hk/en-data/dataset/aahk-team1-flight-info">
          DATA.GOV.HK
        </a>
        . Not affiliated with the Airport Authority. Past delays don&apos;t guarantee future ones.
      </footer>
    </main>
  )
}
