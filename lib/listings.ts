import frozen from "@/data/frozen_listings.json"

import type { FrozenListing } from "@/lib/types"

/**
 * Frozen Boston catalog and centered EBM chips from
 * https://github.com/Obarrie/Rental_Ranking_Model main
 * (8804d2b0ad06460f017a3ea5e0b6cc2d22d16b0f).
 * Copied from outputs/frozen_listings.json. Not refit here.
 */
export const MODEL_COMMIT = "8804d2b0ad06460f017a3ea5e0b6cc2d22d16b0f"
export const MODEL_REPO = "https://github.com/Obarrie/Rental_Ranking_Model"

export const ANCHOR = {
  name: frozen.anchor_name,
  latitude: frozen.anchor_latitude,
  longitude: frozen.anchor_longitude,
}

export const MODEL_B = frozen.B

export const LISTINGS = frozen.listings as FrozenListing[]

const byId = new Map<number, FrozenListing>()
for (const listing of LISTINGS) byId.set(listing.listing_id, listing)

export function listingById(id: number): FrozenListing | undefined {
  return byId.get(id)
}
