// "45 min" stays as it is; an hour or more becomes "15 h 38 min".
export function duration(minutes: number, decimals = 0) {
  if (Number(minutes.toFixed(decimals)) < 60) return `${minutes.toFixed(decimals)} min`
  const whole = Math.round(minutes)
  const rest = whole % 60
  return `${Math.floor(whole / 60)} h${rest ? ` ${rest} min` : ""}`
}
