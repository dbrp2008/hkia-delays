// The address says what is on screen, so a result can be sent to someone:
// /flight/EK383, /rankings, or / for an empty search. A flight that stops over in
// Hong Kong can also name one part: /flight/UA821/from or /to. The server sends
// the same page for all of them, and the page reads the address.

export type View = "search" | "rankings"
// The part arriving from somewhere, the part going to somewhere, or not said.
export type Part = "from" | "to" | ""

// "ek 383" becomes "EK383". This only tidies: the server decides what is a flight.
export const compact = (typed: string) => typed.toUpperCase().replace(/[\s.'"-]/g, "")

export const flightAddress = (number: string, part: Part = "") =>
  number ? `/flight/${encodeURIComponent(number)}${part && `/${part}`}` : "/"

export function readAddress(path: string): { view: View; flight: string; part: Part } {
  if (path === "/rankings") return { view: "rankings", flight: "", part: "" }
  // The number, perhaps a part, and perhaps a slash that some apps add.
  const found = path.match(/^\/flight\/(.+?)(\/from|\/to)?\/*$/)
  let number = found?.[1] ?? ""
  const part = (found?.[2]?.slice(1) ?? "") as Part
  try {
    number = decodeURIComponent(number)
  } catch {
    // A mangled address. Search it as it is, and the page says it isn't a flight.
  }
  return { view: "search", flight: compact(number), part }
}

// A new entry in the browser's history, so that Back returns to the one before.
export function go(path: string) {
  if (window.location.pathname !== path) window.history.pushState(null, "", path)
}
