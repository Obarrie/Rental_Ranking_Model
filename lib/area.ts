import { ANCHOR } from "@/lib/listings"

/**
 * The frozen file has coordinates and no street address, so the note is the
 * direction from South Station. The place named in that direction is a public
 * landmark, not the listing's address, and it does not enter the score.
 */
const TOWARD = [
  "Charlestown and the river",
  "the harbor",
  "the South Boston waterfront",
  "Dorchester Bay",
  "Franklin Park",
  "Roxbury and Jamaica Plain",
  "the Back Bay and the Charles",
  "Beacon Hill and the Common",
] as const

const COMPASS = [
  "north",
  "northeast",
  "east",
  "southeast",
  "south",
  "southwest",
  "west",
  "northwest",
] as const

function bearingDegrees(
  fromLat: number,
  fromLng: number,
  toLat: number,
  toLng: number
): number {
  const phi1 = (fromLat * Math.PI) / 180
  const phi2 = (toLat * Math.PI) / 180
  const delta = ((toLng - fromLng) * Math.PI) / 180
  const y = Math.sin(delta) * Math.cos(phi2)
  const x =
    Math.cos(phi1) * Math.sin(phi2) - Math.sin(phi1) * Math.cos(phi2) * Math.cos(delta)
  return (Math.atan2(y, x) * 180) / Math.PI
}

function distanceKm(
  fromLat: number,
  fromLng: number,
  toLat: number,
  toLng: number
): number {
  const earth = 6371.0088
  const phi1 = (fromLat * Math.PI) / 180
  const phi2 = (toLat * Math.PI) / 180
  const dphi = phi2 - phi1
  const dlng = ((toLng - fromLng) * Math.PI) / 180
  const a =
    Math.sin(dphi / 2) ** 2 +
    Math.cos(phi1) * Math.cos(phi2) * Math.sin(dlng / 2) ** 2
  return earth * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(Math.max(0, 1 - a)))
}

export function areaNote(latitude: number, longitude: number): string {
  const bearing = (bearingDegrees(ANCHOR.latitude, ANCHOR.longitude, latitude, longitude) + 360) % 360
  const sector = Math.round(bearing / 45) % 8
  const far = distanceKm(ANCHOR.latitude, ANCHOR.longitude, latitude, longitude) >= 6
  const reach = far ? `farther ${COMPASS[sector]}` : COMPASS[sector]
  return `Around this pin: ${reach} of South Station, toward ${TOWARD[sector]}.`
}
