"use client"

// A moving strip along the top, like the sign in a train, saying what's new.
// The wording is in lib/updates.ts and the styles are in app/globals.css.
import { Pause, Play } from "lucide-react"
import { useEffect, useRef, useState } from "react"

import { UPDATES } from "@/lib/updates"

const SPEED = 70 // pixels a second, so it moves the same on any screen

export function UpdateBanner() {
  const view = useRef<HTMLDivElement>(null)
  const round = useRef<HTMLSpanElement>(null) // one copy of the whole list
  const [paused, setPaused] = useState(false)
  const [copies, setCopies] = useState(1)
  const [seconds, setSeconds] = useState(30)

  // The list is repeated until it is at least as wide as the strip, or a gap would show.
  useEffect(() => {
    if (!view.current || !round.current) return
    const measure = () => {
      const width = round.current?.offsetWidth
      if (!width || !view.current) return // not shown, for people who turn motion off
      const needed = Math.ceil(view.current.clientWidth / width)
      setCopies(needed)
      setSeconds((needed * width) / SPEED)
    }
    // Runs at once, and again whenever the screen or the font changes the widths.
    const watcher = new ResizeObserver(measure)
    watcher.observe(view.current)
    watcher.observe(round.current)
    return () => watcher.disconnect()
  }, [])

  if (UPDATES.length === 0) return null

  // The strip slides left by half its length and starts again, so both halves must match.
  const rounds = Array.from({ length: copies * 2 }, (_, i) => (
    <span key={i} ref={i === 0 ? round : undefined} className="news-round">
      {UPDATES.map((text) => (
        <span key={text} className="news-item">
          {text}
        </span>
      ))}
    </span>
  ))

  const Icon = paused ? Play : Pause

  return (
    <div role="region" aria-label="What's new" className={paused ? "news news-paused" : "news"}>
      <div className="news-tag">NEW</div>
      <div ref={view} className="news-window">
        {/* Screen readers, and people who turn motion off, get this plain list instead. */}
        <ul className="news-list">
          {UPDATES.map((text) => (
            <li key={text}>{text}</li>
          ))}
        </ul>
        <div aria-hidden className="news-track" style={{ animationDuration: `${seconds}s` }}>
          {rounds}
        </div>
      </div>
      <button type="button" aria-label={paused ? "Play the updates" : "Pause the updates"} onClick={() => setPaused(!paused)}>
        <Icon className="size-3" fill="currentColor" />
      </button>
    </div>
  )
}
