// The search box, with flight numbers suggested while someone types.

import { useCallback, useState } from "react"

import { Input } from "@/components/ui/input"
import { compact } from "@/lib/address"

type Offer = [number: string, place: string] // ["QF 128", "to Sydney"]
export type Known = { numbers: Offer[]; codes: Record<string, string> } // codes: { CPA: "CX" }

const MOST = 6 // never offer more than this
const NOTHING: Known = { numbers: [], codes: {} }

let saved: Promise<Known> | null = null // the list is fetched once, then reused

function fetchNumbers() {
  saved ??= fetch("/api/numbers")
    .then((reply) => (reply.ok ? reply.json() : Promise.reject()))
    .then((data) => data as Known)
    .catch(() => {
      saved = null // try again next time
      return NOTHING
    })
  return saved
}

// The list of numbers, empty until load() has been called and answered.
export function useNumbers() {
  const [known, setKnown] = useState(NOTHING)
  const load = useCallback(() => void fetchNumbers().then(setKnown), [])
  return [known, load] as const
}

// The numbers that start the way the typed text does. "QF" gives Qantas flights,
// "qf1" gives QF 1 and QF 128, "cpa" gives Cathay flights as CPA numbers, and
// "380" gives EK 380.
export function matches(typed: string, { numbers, codes }: Known) {
  let start = compact(typed)
  // "CPA52" is "CX52". Only a whole 3-letter code is swapped, as "CP" is an airline of its own.
  const long = start.slice(0, 3)
  if (codes[long]) start = codes[long] + start.slice(3)
  // "AC 008" is AC 8, so zeros in front of the number are dropped, with or without
  // an airline code. While only zeros are typed, "AC 0" still offers every AC flight.
  start = start.replace(/^([A-Z]{2}|[A-Z][0-9]|[0-9][A-Z])?0+/, "$1")
  if (!start) return []
  const digits = /^[0-9]+$/.test(start)
  const found = numbers.filter(([number]) => {
    const [code, rest] = number.split(" ")
    return (code + rest).startsWith(start) || (digits && rest.startsWith(start))
  })
  // The exact number first. The others keep the server's order, busiest first.
  const exact = found.findIndex(([number]) => number.replace(" ", "") === start)
  if (exact > 0) found.unshift(...found.splice(exact, 1))
  // Someone who typed the 3-letter code is offered the numbers written that way.
  return found.slice(0, MOST).map(([number, place]): Offer =>
    codes[long] ? [`${long} ${number.split(" ")[1]}`, place] : [number, place],
  )
}

type Props = {
  value: string
  known: Known
  onFocus: () => void
  onChange: (text: string) => void
  onPick: (number: string) => void
}

export function FlightSearch({ value, known, onFocus, onChange, onPick }: Props) {
  const [open, setOpen] = useState(false)
  const [chosen, setChosen] = useState(-1) // moved with the arrow keys, -1 for none
  const offers = open ? matches(value, known) : []

  function pick(number: string) {
    setOpen(false)
    onPick(number)
  }

  function keyDown(event: React.KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault() // or the cursor jumps to the end of the text
      setOpen(true)
      if (!offers.length) return
      // From the typed text, through the list, and round again.
      const step = event.key === "ArrowDown" ? 1 : -1
      setChosen(((chosen + step + offers.length + 2) % (offers.length + 1)) - 1)
    } else if (event.key === "Escape") {
      setOpen(false)
    } else if (event.key === "Enter") {
      if (offers[chosen]) {
        event.preventDefault() // pick this one instead of sending what was typed
        pick(offers[chosen][0])
      } else setOpen(false)
    }
  }

  return (
    <div className="relative min-w-0 flex-1 basis-64">
      <Input
        role="combobox"
        aria-label="Flight number"
        aria-autocomplete="list"
        aria-expanded={offers.length > 0}
        aria-controls="flight-offers"
        aria-activedescendant={offers[chosen] ? `offer-${chosen}` : undefined}
        autoComplete="off"
        placeholder="EK 383"
        value={value}
        onChange={(event) => {
          setOpen(true)
          setChosen(-1)
          onChange(event.target.value)
        }}
        onFocus={onFocus}
        onBlur={() => setOpen(false)}
        onKeyDown={keyDown}
        className="h-14 font-mono text-xl font-bold uppercase md:text-xl"
      />
      <ul
        id="flight-offers"
        role="listbox"
        aria-label="Matching flights"
        hidden={offers.length === 0}
        className="absolute inset-x-0 top-full z-20 mt-1 overflow-hidden rounded-lg border bg-popover text-popover-foreground shadow-lg"
      >
        {offers.map(([number, place], index) => (
          <li
            key={number}
            id={`offer-${index}`}
            role="option"
            aria-selected={index === chosen}
            className="flex cursor-pointer items-baseline gap-3 px-3 py-2.5 hover:bg-muted aria-selected:bg-muted"
            // Without this the box loses focus, and the list closes before the click.
            onMouseDown={(event) => event.preventDefault()}
            onClick={() => pick(number)}
          >
            <span className="font-mono font-bold whitespace-nowrap text-amber-text">{number}</span>
            <span className="text-sm">{place}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}
