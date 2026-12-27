// A figure with its label.

export function Stat({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="rounded-xl bg-muted p-3 sm:p-4">
      <div className="font-mono text-3xl font-bold">{children}</div>
      <div className="mt-1 text-sm text-muted-foreground">{label}</div>
    </div>
  )
}
