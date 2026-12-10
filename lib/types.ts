export type FrozenListing = {
  listing_id: number
  rent: number
  commute_min: number
  size_sqft: number
  beds: number | null
  latitude: number
  longitude: number
  paid_boost: number
  paid_boost_source: string
  injected_points: number
  points_rent: number
  points_commute: number
  points_size: number
  points_paid_boost: number
  baseline: number
  fit_score: number
  base_fit_score: number
}

export type Weights = {
  size: number
  rent: number
  commute: number
  paid: number
}

export type ScoredListing = FrozenListing & {
  size_line: number
  rent_line: number
  commute_line: number
  paid_line: number
  score: number
  /** Stored commute minutes times the hourly traffic factor. */
  minutes: number
}

export type BedFilter = "any" | 0 | 1 | 2 | 3 | 4 | 5

export type SortKey = "score" | "price" | "size" | "commute"

export type ColorMode = "light" | "dark"
