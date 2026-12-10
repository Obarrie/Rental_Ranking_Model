import type { FrozenListing, ScoredListing, Weights } from "./types"

/**
 * Even weights are 1 on every line. That is the model's own chip sum:
 * baseline + points_rent + points_commute + points_size + points_paid_boost
 * equals fit_score. See rental_ranking.modeling.display_total and the M1
 * weight check, which uses baseline + points @ weight.
 *
 * Sliders scale those stored lines. They do not refit the EBM. Rent and
 * commute lines are already signed, so a higher weight makes a penalty
 * more negative and a credit more positive.
 */
export const EVEN_WEIGHTS: Weights = {
  size: 1,
  rent: 1,
  commute: 1,
  paid: 1,
}

export function isEvenWeights(weights: Weights): boolean {
  return (
    weights.size === 1 &&
    weights.rent === 1 &&
    weights.commute === 1 &&
    weights.paid === 1
  )
}

export function scoreListing(
  listing: FrozenListing,
  weights: Weights,
  trafficFactor: number
): ScoredListing {
  const size_line = weights.size * listing.points_size
  const rent_line = weights.rent * listing.points_rent
  const commute_line = weights.commute * listing.points_commute * trafficFactor
  const paid_line = weights.paid * listing.points_paid_boost
  const score = listing.baseline + size_line + rent_line + commute_line + paid_line
  return {
    ...listing,
    size_line,
    rent_line,
    commute_line,
    paid_line,
    score,
    minutes: listing.commute_min * trafficFactor,
  }
}

export function matchesModelScore(listing: ScoredListing): boolean {
  return Math.abs(listing.score - listing.fit_score) < 1e-9
}

function toCents(value: number): number {
  const sign = value < 0 ? -1 : 1
  return sign * Math.round(Math.abs(value) * 100 + 1e-8)
}

export type PrintedLines = {
  baseline: number
  size: number
  rent: number
  commute: number
  paid: number
  score: number
}

/**
 * Round the score and each stored line to cents. The baseline is the shared
 * intercept (intercept plus the paid shape at tier 0), so it is rounded on
 * its own and never used to absorb a one-cent remainder from the other lines.
 * That remainder is why some cards used to print 0.03 or 0.05.
 */
export function printedLines(listing: ScoredListing): PrintedLines {
  return {
    baseline: toCents(listing.baseline) / 100,
    size: toCents(listing.size_line) / 100,
    rent: toCents(listing.rent_line) / 100,
    commute: toCents(listing.commute_line) / 100,
    paid: toCents(listing.paid_line) / 100,
    score: toCents(listing.score) / 100,
  }
}

export function formatCents(value: number): string {
  const sign = value < 0 ? "−" : ""
  return sign + Math.abs(value).toFixed(2)
}

export function formatDollars(value: number): string {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: value % 1 === 0 ? 0 : 2,
  }).format(value)
}

export function formatSqft(value: number): string {
  return `${new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 }).format(value)} ft²`
}

const LINE_ORDER = [
  ["size", "Size"],
  ["rent", "Rent"],
  ["commute", "Commute"],
  ["paid", "Paid"],
] as const

/**
 * The line with the greatest absolute contribution. That is the term that
 * moves this score the most. Ties keep the earlier name: size, rent,
 * commute, then paid. A zero tie means the weights left every line at 0.
 */
export function largestLineLabel(listing: ScoredListing): string {
  const values = {
    size: listing.size_line,
    rent: listing.rent_line,
    commute: listing.commute_line,
    paid: listing.paid_line,
  }
  let best = ""
  let bestAbs = -1
  for (const [key, label] of LINE_ORDER) {
    const magnitude = Math.abs(values[key])
    if (magnitude > bestAbs + 1e-9) {
      bestAbs = magnitude
      best = label
    }
  }
  if (bestAbs <= 1e-9) return "The four lines are tied."
  return `${best} is the largest line.`
}

export function bedsLabel(beds: number | null): string {
  if (beds === null) return "Beds not in the file"
  if (beds === 0) return "Studio"
  if (beds === 1) return "1 bed"
  return `${beds} beds`
}
