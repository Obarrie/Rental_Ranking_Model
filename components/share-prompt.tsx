"use client"

import { Button } from "@/components/ui/button"
import { setShareChoice, useShareChoice } from "@/lib/share"

export function SharePrompt() {
  const choice = useShareChoice()

  return (
    <div className="flex h-full flex-col justify-between gap-2">
      <p className="text-sm leading-snug">
        Will you share the time you usually leave? This tab stores yes or no
        only. Not the clock, not an address, not income. Saying no leaves the
        clock on.
      </p>
      {choice === null ? (
        <div className="flex gap-2">
          <Button type="button" size="sm" onClick={() => setShareChoice("yes")}>
            Yes
          </Button>
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={() => setShareChoice("no")}
          >
            No
          </Button>
        </div>
      ) : (
        <p className="text-xs text-muted-foreground">
          Recorded for this tab: {choice}.
        </p>
      )}
    </div>
  )
}
