// Switches between light and dark, and remembers the choice on this device.
// The "dark" class on <html> decides the colours, so no React state is needed.
import { Button } from "@/components/ui/button"

function toggle() {
  const root = document.documentElement
  // Buttons normally fade between colours. During a theme switch that looks like
  // flicker, because everything else changes at once, so fading is paused.
  root.classList.add("theme-switching")
  const dark = root.classList.toggle("dark")
  void root.offsetHeight // apply the new colours now, while fading is off
  root.classList.remove("theme-switching")
  try {
    localStorage.setItem("theme", dark ? "dark" : "light")
  } catch {
    // Storage can be blocked. The switch still works until the page is reloaded.
  }
}

export function ThemeToggle() {
  return (
    <Button variant="outline" className="h-10" onClick={toggle}>
      {/* Both labels share one spot, so the button is as wide as the longer one in either
          mode, and the buttons beside it stay put. Only the visible one is read aloud. */}
      <span className="grid justify-items-center">
        <span className="col-start-1 row-start-1 dark:invisible">Dark mode</span>
        <span className="invisible col-start-1 row-start-1 dark:visible">Light mode</span>
      </span>
    </Button>
  )
}
