"use client"

import { useSyncExternalStore } from "react"

export const SHARE_KEY = "rr-share-leave"

export type ShareChoice = "yes" | "no" | null

const listeners = new Set<() => void>()

function readChoice(): ShareChoice {
  if (typeof window === "undefined") return null
  const value = window.sessionStorage.getItem(SHARE_KEY)
  return value === "yes" || value === "no" ? value : null
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

export function setShareChoice(choice: "yes" | "no") {
  window.sessionStorage.setItem(SHARE_KEY, choice)
  listeners.forEach((listener) => listener())
}

export function useShareChoice(): ShareChoice {
  return useSyncExternalStore(subscribe, readChoice, () => null)
}
