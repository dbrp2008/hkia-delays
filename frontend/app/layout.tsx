import type { Metadata } from "next"
import { JetBrains_Mono, Space_Grotesk } from "next/font/google"

import "./globals.css"
import { cn } from "@/lib/utils"

const sans = Space_Grotesk({ subsets: ["latin"], variable: "--font-sans" })
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono" })

export const metadata: Metadata = {
  title: "HKG Delay Board",
  description: "How often flights to and from Hong Kong airport are late.",
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    // The departure-board design is dark only.
    <html lang="en" className={cn("dark antialiased font-sans", sans.variable, mono.variable)}>
      <body>{children}</body>
    </html>
  )
}
