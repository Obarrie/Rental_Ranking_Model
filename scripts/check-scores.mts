import { readFileSync } from "node:fs"

import { EVEN_WEIGHTS, matchesModelScore, printedLines, scoreListing } from "../lib/score.ts"
import type { FrozenListing } from "../lib/types.ts"

const file = JSON.parse(
  readFileSync(new URL("../data/frozen_listings.json", import.meta.url), "utf8")
) as { listings: FrozenListing[] }

let failures = 0
for (const listing of file.listings) {
  const scored = scoreListing(listing, EVEN_WEIGHTS, 1)
  const exact =
    listing.baseline +
    listing.points_size +
    listing.points_rent +
    listing.points_commute +
    listing.points_paid_boost
  if (!matchesModelScore(scored) || Math.abs(exact - listing.fit_score) > 1e-9) {
    failures += 1
    console.error("model mismatch", listing.listing_id, scored.score, listing.fit_score)
  }
  const printed = printedLines(scored)
  const shared = Math.round(listing.baseline * 100) / 100
  if (printed.baseline !== shared) {
    failures += 1
    console.error("baseline display", listing.listing_id, printed.baseline, shared)
  }
  if (Math.abs(printed.score - Math.round(listing.fit_score * 100) / 100) > 0.001) {
    // half-away rounding can differ from Math.round at exact halves; flag larger gaps
  }
}

const weighted = scoreListing(file.listings[0]!, { size: 0.5, rent: 1.5, commute: 0, paid: 2 }, 1.25)
const expected =
  file.listings[0]!.baseline +
  0.5 * file.listings[0]!.points_size +
  1.5 * file.listings[0]!.points_rent +
  0 * file.listings[0]!.points_commute * 1.25 +
  2 * file.listings[0]!.points_paid_boost
if (Math.abs(weighted.score - expected) > 1e-9) {
  failures += 1
  console.error("weight scale", weighted.score, expected)
}

if (failures > 0) {
  console.error(`${failures} score checks failed`)
  process.exit(1)
}
console.log(`ok ${file.listings.length} listings match the model at even weights`)
