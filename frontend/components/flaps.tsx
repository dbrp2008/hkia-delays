// Split-flap tiles, like an airport departure board: one tile per character.
// React draws the right characters. A flip only changes what a tile shows for a
// moment, and always finishes on the character React drew.
import { useEffect, useLayoutEffect, useRef } from "react"

import { cn } from "@/lib/utils"

const LETTERS = " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789%."
const STEP = 70 // milliseconds each letter is shown
const still = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches

// Flips every tile inside an element, one after another from the left.
// "blank" empties them first, for tiles that are only just appearing.
// Returns a function that stops the flip early.
function flip(group: Element, delay = 0, blank = false) {
  const tiles = [...group.querySelectorAll<HTMLElement>(".flap")]
  if (still() || tiles.length === 0) return () => {}

  // Change the text React made rather than replace it, so React can still update it.
  const show = (tile: HTMLElement, character: string) => {
    if (tile.firstChild) tile.firstChild.nodeValue = character
  }
  if (blank) tiles.forEach((tile) => show(tile, " "))

  const shown: number[] = []
  const start = performance.now()
  let frame = requestAnimationFrame(function draw(now) {
    let busy = false
    tiles.forEach((tile, index) => {
      const final = tile.dataset.c!
      const end = Math.max(0, LETTERS.indexOf(final))
      const steps = 4 + (end % 7) // so that they don't all stop together
      const step = Math.min(steps, Math.floor((now - start - delay - index * 22) / STEP))
      if (step < steps) busy = true
      if (step < 0 || step === shown[index]) return
      shown[index] = step
      const passing = LETTERS[(end - (steps - step) + LETTERS.length) % LETTERS.length]
      show(tile, step === steps || final === " " ? final : passing)
      tile.animate([{ transform: "scaleY(0.15)", opacity: 0.5 }, {}], STEP)
    })
    if (busy) frame = requestAnimationFrame(draw)
  })

  return () => {
    cancelAnimationFrame(frame)
    tiles.forEach((tile) => show(tile, tile.dataset.c!))
  }
}

type Props = { text: string; className?: string; delay?: number; style?: React.CSSProperties }

// The size of a tile is set by a class on this or on anything around it.
export function Flaps({ text, className, delay = 0, style }: Props) {
  const ref = useRef<HTMLSpanElement>(null)
  useLayoutEffect(() => flip(ref.current!, delay, true), [text, delay])

  return (
    <span ref={ref} role="img" aria-label={text} style={style} className={cn("inline-flex gap-0.5", className)}>
      {[...text.toUpperCase()].map((character, index) => (
        <span key={index} aria-hidden="true" className="flap" data-c={character}>
          {character}
        </span>
      ))}
    </span>
  )
}

const EVERY = [6000, 14000] // milliseconds: the shortest and longest wait

// Now and then, flips one thing marked "data-flip" that is on the screen, so people
// see that the boards move. Only one at a time, and never in a tab nobody is looking at.
export function useIdleFlips() {
  useEffect(() => {
    if (still()) return
    let timer: ReturnType<typeof setTimeout>

    function later() {
      timer = setTimeout(
        () => {
          const inView = [...document.querySelectorAll("[data-flip]")].filter((group) => {
            const box = group.getBoundingClientRect()
            return box.height > 0 && box.top >= 0 && box.bottom <= window.innerHeight
          })
          if (!document.hidden && inView.length) flip(inView[Math.floor(Math.random() * inView.length)])
          later()
        },
        EVERY[0] + Math.random() * (EVERY[1] - EVERY[0]),
      )
    }

    later()
    return () => clearTimeout(timer)
  }, [])
}
