// A figure with its label, and the split-flap tiles used on the summary.

export function Stat({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="rounded-xl bg-muted p-4">
      <div className="font-mono text-3xl font-bold">{children}</div>
      <div className="mt-1 text-sm text-muted-foreground">{label}</div>
    </div>
  )
}

export function Flap({ text }: { text: string }) {
  return (
    <span className="flex gap-1" role="img" aria-label={text}>
      {[...text].map((character, index) => (
        <span
          key={index}
          aria-hidden="true"
          className="flap rounded-md bg-black px-2 py-1 text-white"
          style={{ animationDelay: `${index * 90}ms` }}
        >
          {character}
        </span>
      ))}
    </span>
  )
}
