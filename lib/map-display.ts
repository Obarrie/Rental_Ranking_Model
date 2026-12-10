import { LISTINGS } from "@/lib/listings"

export type MapPoint = [number, number]

/**
 * Map-only placement for listings that share one stored coordinate.
 * Each one sits on a ring this far from that point, ordered by listing id.
 * Stored latitude and longitude are not rewritten.
 */
const RING_RADIUS_METERS = 48
const METERS_PER_DEGREE_LAT = 111_320

function onRing(
  latitude: number,
  longitude: number,
  index: number,
  count: number
): MapPoint {
  const angle = (2 * Math.PI * index) / count
  const north = RING_RADIUS_METERS * Math.cos(angle)
  const east = RING_RADIUS_METERS * Math.sin(angle)
  return [
    latitude + north / METERS_PER_DEGREE_LAT,
    longitude +
      east / (METERS_PER_DEGREE_LAT * Math.cos((latitude * Math.PI) / 180)),
  ]
}

const byId = new Map<number, MapPoint>()

const groups = new Map<
  string,
  { latitude: number; longitude: number; ids: number[] }
>()
for (const listing of LISTINGS) {
  const key = `${listing.latitude},${listing.longitude}`
  const group = groups.get(key)
  if (group) {
    group.ids.push(listing.listing_id)
  } else {
    groups.set(key, {
      latitude: listing.latitude,
      longitude: listing.longitude,
      ids: [listing.listing_id],
    })
  }
}

for (const group of groups.values()) {
  const ids = group.ids.sort((a, b) => a - b)
  if (ids.length < 2) {
    byId.set(ids[0]!, [group.latitude, group.longitude])
    continue
  }
  ids.forEach((id, index) => {
    byId.set(id, onRing(group.latitude, group.longitude, index, ids.length))
  })
}

/** Display coordinate for the map. Missing ids have no point. */
export function mapDisplayPoint(id: number): MapPoint | undefined {
  return byId.get(id)
}
