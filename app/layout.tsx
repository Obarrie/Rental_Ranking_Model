import type { Metadata } from "next"
import { Fraunces, Geist, Geist_Mono } from "next/font/google"
import Script from "next/script"

import "./globals.css"

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
})

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
})

const fraunces = Fraunces({
  variable: "--font-fraunces",
  subsets: ["latin"],
})

export const metadata: Metadata = {
  title: "Boston rental ranking",
  description:
    "Rank frozen Boston listings with the fitted size, rent, commute, and paid lines.",
}

const themeScript = `
try {
  var mode = sessionStorage.getItem("rr-color-mode");
  document.documentElement.classList.toggle("dark", mode !== "light");
} catch (e) {}
`

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} ${fraunces.variable} dark h-full antialiased`}
      suppressHydrationWarning
    >
      <body className="min-h-full flex flex-col">
        <Script id="rr-color-mode" strategy="beforeInteractive">
          {themeScript}
        </Script>
        {children}
      </body>
    </html>
  )
}
