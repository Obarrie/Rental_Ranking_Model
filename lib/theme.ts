"use client"

import { useSyncExternalStore } from "react"

import type { ColorMode } from "@/lib/types"

export const COLOR_MODE_KEY = "rr-color-mode"

const listeners = new Set<() => void>()

function readMode(): ColorMode {
  if (typeof window === "undefined") return "dark"
  return window.sessionStorage.getItem(COLOR_MODE_KEY) === "light" ? "light" : "dark"
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function setColorMode(mode: ColorMode) {
  window.sessionStorage.setItem(COLOR_MODE_KEY, mode)
  document.documentElement.classList.toggle("dark", mode === "dark")
  listeners.forEach((listener) => listener())
}

export function useColorMode(): ColorMode {
  return useSyncExternalStore(subscribe, readMode, () => "dark" as ColorMode)
}
