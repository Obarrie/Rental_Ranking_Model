"use client"

import { Badge } from "@/components/ui/badge"
import { areaNote } from "@/lib/area"
import {
  bedsLabel,
  formatCents,
  formatDollars,
  formatSqft,
  largestLineLabel,
  printedLines,
} from "@/lib/score"
import type { Ref } from "react"

import type { ScoredListing } from "@/lib/types"
import { cn } from "@/lib/utils"

export function ListingCard({
  listing,
  selected,
  onSelect,
  rowRef,
}: {
  listing: ScoredListing
  selected: boolean
  onSelect: (id: number) => void
  rowRef?: Ref<HTMLLIElement>
}) {
  const lines = printedLines(listing)
  const sponsored = listing.paid_boost > 0
  const commuteDetail =
    Math.abs(listing.minutes - listing.commute_min) < 0.05
      ? "to South Station"
      : `stored ${listing.commute_min.toFixed(1)}`

  return (
    <li
      ref={rowRef}
      className="border-b border-border"
      style={{
        overflowAnchor: "none",
        contentVisibility: "auto",
        containIntrinsicSize: "auto 220px",
      }}
    >
      <button
        type="button"
        onClick={() => onSelect(listing.listing_id)}
        data-listing-id={listing.listing_id}
        data-score={listing.score}
        data-fit-score={listing.fit_score}
        className={cn(
          "flex w-full flex-col gap-3 px-4 py-3 text-left transition-colors hover:bg-muted/40 sm:px-5",
          selected && "bg-muted/60"
        )}
      >
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="text-xs text-muted-foreground">
              Boston
              <span aria-hidden> · </span>
              {bedsLabel(listing.beds)}
            </p>
            <h3 className="text-sm font-medium">Listing {listing.listing_id}</h3>
            {/* Surroundings from the stored coordinates. Not a home address. */}
            <p className="mt-1 text-xs leading-snug text-muted-foreground">
              {areaNote(listing.latitude, listing.longitude)}
            </p>
            <p className="mt-1 text-xs leading-snug">{largestLineLabel(listing)}</p>
          </div>
          <div className="flex shrink-0 flex-col items-end gap-1">
            {sponsored ? (
              <Badge variant="outline" className="tracking-wide uppercase">
                Sponsored
              </Badge>
            ) : (
              <span className="h-5" aria-hidden />
            )}
            <p className="font-display text-3xl leading-none tabular-nums tracking-tight">
              {formatCents(lines.score)}
            </p>
            <p className="text-[10px] tracking-[0.14em] text-muted-foreground uppercase">
              Score
            </p>
          </div>
        </div>

        <div className="grid grid-cols-4 gap-x-2">
          {(
            [
              ["Size", formatSqft(listing.size_sqft), "", lines.size],
              ["Rent", formatDollars(listing.rent), "", lines.rent],
              [
                "Commute",
                `${listing.minutes.toFixed(1)} min`,
                commuteDetail,
                lines.commute,
              ],
              ["Paid", formatCents(lines.paid), `tier ${listing.paid_boost}`, lines.paid],
            ] as const
          ).map(([label, value, detail, line]) => (
            <div key={label} className="min-w-0">
              <p className="text-[10px] tracking-wide text-muted-foreground uppercase">
                {label}
              </p>
              <p className="truncate text-sm tabular-nums">{value}</p>
              <p className="h-4 truncate text-[10px] text-muted-foreground tabular-nums">
                {detail}
              </p>
              <p
                className={cn(
                  "text-xs tabular-nums",
                  line < 0 ? "text-muted-foreground" : "text-foreground"
                )}
              >
                {formatCents(line)}
              </p>
            </div>
          ))}
        </div>

        {/*
          The baseline is the shared intercept, rounded once to the cent.
          Do not shift it so the rounded lines add to the rounded score.
        */}
        <p className="text-[11px] leading-snug text-muted-foreground tabular-nums">
          baseline {formatCents(lines.baseline)} + size {formatCents(lines.size)} +
          rent {formatCents(lines.rent)} + commute {formatCents(lines.commute)} +
          paid {formatCents(lines.paid)} = {formatCents(lines.score)}
        </p>
      </button>
    </li>
  )
}
