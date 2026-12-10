"use client"

import { useEffect } from "react"

import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { setColorMode, useColorMode } from "@/lib/theme"

export function AppearanceToggle() {
  const mode = useColorMode()

  useEffect(() => {
    document.documentElement.classList.toggle("dark", mode === "dark")
  }, [mode])

  return (
    <ToggleGroup
      type="single"
      variant="outline"
      size="sm"
      spacing={0}
      value={mode}
      aria-label="Appearance"
      onValueChange={(value) => {
        if (value === "light" || value === "dark") setColorMode(value)
      }}
    >
      <ToggleGroupItem value="light">Light</ToggleGroupItem>
      <ToggleGroupItem value="dark">Dark</ToggleGroupItem>
    </ToggleGroup>
  )
}
