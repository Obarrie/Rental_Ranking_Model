import type { BedFilter, ScoredListing, SortKey } from "@/lib/types"

export type PileControls = {
  beds: BedFilter
  maxRent: number | null
  sort: SortKey
}

export function applyPile(
  rows: ScoredListing[],
  controls: PileControls
): { pile: ScoredListing[]; emptyBecause: string | null } {
  const byBeds =
    controls.beds === "any" ? rows : rows.filter((row) => row.beds === controls.beds)
  const byRent =
    controls.maxRent === null
      ? rows
      : rows.filter((row) => row.rent <= controls.maxRent!)
  const pile = byBeds.filter((row) =>
    controls.maxRent === null ? true : row.rent <= controls.maxRent
  )
  sortPile(pile, controls.sort)

  if (pile.length > 0) return { pile, emptyBecause: null }

  const bedsEmptied = controls.beds !== "any" && byBeds.length === 0
  const rentEmptied = controls.maxRent !== null && byRent.length === 0
  if (bedsEmptied && rentEmptied) {
    return { pile, emptyBecause: "bedrooms and the max rent together" }
  }
  if (bedsEmptied) return { pile, emptyBecause: "bedrooms" }
  if (rentEmptied) return { pile, emptyBecause: "the max rent" }
  if (controls.beds !== "any" && controls.maxRent !== null) {
    return { pile, emptyBecause: "bedrooms and the max rent together" }
  }
  return { pile, emptyBecause: "the catalog" }
}

function sortPile(pile: ScoredListing[], sort: SortKey) {
  pile.sort((a, b) => {
    const id = a.listing_id - b.listing_id
    if (sort === "price") return a.rent - b.rent || id
    if (sort === "size") return b.size_sqft - a.size_sqft || id
    if (sort === "commute") return a.minutes - b.minutes || id
    return b.score - a.score || id
  })
}
