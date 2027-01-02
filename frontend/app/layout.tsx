import type { Metadata } from "next"
import { JetBrains_Mono, Space_Grotesk } from "next/font/google"

import "./globals.css"
import { UpdateBanner } from "@/components/update-banner"
import { cn } from "@/lib/utils"

const sans = Space_Grotesk({ subsets: ["latin"], variable: "--font-sans" })
const mono = JetBrains_Mono({ subsets: ["latin"], variable: "--font-mono" })

export const metadata: Metadata = {
  title: "HKG Delay Board",
  description: "How often flights to and from Hong Kong airport are late.",
}

// Runs before the page is drawn, so there is no flash of the wrong colours.
// It uses the saved choice, or the device's setting if there isn't one.
const themeScript = `(function(){var t=null;try{t=localStorage.getItem("theme")}catch(e){}if(t==="light"||(!t&&matchMedia("(prefers-color-scheme: light)").matches))document.documentElement.classList.remove("dark")})()`

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    // The script may remove "dark" before React loads, so React is told not to complain.
    <html lang="en" suppressHydrationWarning className={cn("dark antialiased font-sans", sans.variable, mono.variable)}>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body>
        <UpdateBanner />
        {children}
      </body>
    </html>
  )
}
