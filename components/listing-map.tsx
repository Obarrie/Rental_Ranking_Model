"use client"

import { memo, useEffect, useMemo, useRef } from "react"
import {
  CircleMarker,
  MapContainer,
  TileLayer,
  Tooltip,
  useMap,
} from "react-leaflet"
import L from "leaflet"
import type { LatLngExpression, PathOptions } from "leaflet"
import "leaflet/dist/leaflet.css"

import { ANCHOR, listingById } from "@/lib/listings"
import { mapDisplayPoint } from "@/lib/map-display"
import { useColorMode } from "@/lib/theme"
import type { FrozenListing } from "@/lib/types"

const TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png"

// One teardrop for the selected listing. The tip is the anchor, so it sits
// on that row's map display point. Listings that share a stored coordinate
// are drawn on a ring around it; the stored latitude and longitude stay put.
// Overlay markers are not inverted with the dark tiles, and the red, white,
// and near-black drawing reads on both the light tiles and the dark ones.
const SELECTION_ICON = L.divIcon({
  className: "selection-pin",
  iconSize: [32, 44],
  iconAnchor: [16, 42],
  tooltipAnchor: [0, -36],
  html: `<svg xmlns="http://www.w3.org/2000/svg" width="32" height="44" viewBox="0 0 32 44" aria-hidden="true">
    <path d="M16 42.2C16 42.2 3 26.2 3 16.2a13 13 0 1 1 26 0C29 26.2 16 42.2 16 42.2Z" fill="#d61f26" stroke="#1a120c" stroke-width="2"/>
    <circle cx="16" cy="16.2" r="5.2" fill="#ffffff" stroke="#1a120c" stroke-width="1.5"/>
  </svg>`,
})

function TileTone() {
  const map = useMap()
  const mode = useColorMode()

  useEffect(() => {
    const pane = map.getPane("tilePane")
    if (!pane) return
    // Invert only the tiles. Pins stay in the overlay pane, so they are not filtered.
    pane.style.filter =
      mode === "dark"
        ? "grayscale(0.65) invert(100%) hue-rotate(180deg) brightness(95%) contrast(105%)"
        : "none"
  }, [map, mode])

  return null
}

function MapCamera({
  membershipKey,
  selectedId,
}: {
  membershipKey: string
  selectedId: number | null
}) {
  const map = useMap()
  const fittedKey = useRef<string | null>(null)
  const flownId = useRef<number | null>(null)

  useEffect(() => {
    if (fittedKey.current === membershipKey) return
    fittedKey.current = membershipKey
    const ids = membershipKey.length === 0 ? [] : membershipKey.split(",").map(Number)
    const points: [number, number][] = ids.flatMap((id) => {
      const point = mapDisplayPoint(id)
      return point ? [point] : []
    })
    points.push([ANCHOR.latitude, ANCHOR.longitude])
    if (points.length === 0) return
    map.fitBounds(points, { padding: [28, 28], animate: false })
  }, [map, membershipKey])

  useEffect(() => {
    if (selectedId === null) {
      flownId.current = null
      return
    }
    if (flownId.current === selectedId) return
    const row = listingById(selectedId)
    const point = mapDisplayPoint(selectedId)
    if (!row || !point) return
    flownId.current = selectedId
    // A shared coordinate is drawn on a 48m ring. Zoom in so that move is visible.
    const spread = point[0] !== row.latitude || point[1] !== row.longitude
    map.flyTo(point, Math.max(map.getZoom(), spread ? 17 : 14), {
      duration: 0.35,
    })
  }, [map, selectedId])

  return null
}

function SelectionPin({ selectedId }: { selectedId: number | null }) {
  const map = useMap()
  const listing = selectedId == null ? undefined : listingById(selectedId)

  useEffect(() => {
    if (!listing) return
    const point = mapDisplayPoint(listing.listing_id)
    if (!point) return
    // Build the pin from this row's display point. Replacing the marker when
    // the id changes is what moves it. Score updates do not change the id.
    const marker = L.marker(point, {
      icon: SELECTION_ICON,
      zIndexOffset: 1000,
      keyboard: false,
    })
    marker.bindTooltip(`Listing ${listing.listing_id}`, { direction: "top" })
    marker.addTo(map)
    const el = marker.getElement()
    if (el) {
      el.dataset.pinId = String(listing.listing_id)
      el.dataset.pinLat = String(point[0])
      el.dataset.pinLng = String(point[1])
    }
    return () => {
      map.removeLayer(marker)
    }
  }, [listing, map])

  return null
}

const ListingPin = memo(function ListingPin({
  listing,
  selected,
  onSelect,
}: {
  listing: FrozenListing
  selected: boolean
  onSelect: (id: number) => void
}) {
  const center = useMemo<LatLngExpression>(() => {
    return mapDisplayPoint(listing.listing_id) ?? [listing.latitude, listing.longitude]
  }, [listing.listing_id, listing.latitude, listing.longitude])
  const pathOptions = useMemo<PathOptions>(
    () => ({
      color: selected ? "#1c1915" : listing.paid_boost > 0 ? "#8a6a3b" : "#5c564e",
      weight: selected ? 2 : 1,
      fillColor: listing.paid_boost > 0 ? "#c4a574" : "#efeae2",
      fillOpacity: 0.95,
    }),
    [listing.paid_boost, selected]
  )
  const handlers = useMemo(
    () => ({
      click: () => onSelect(listing.listing_id),
    }),
    [listing.listing_id, onSelect]
  )

  return (
    <CircleMarker
      center={center}
      radius={selected ? 8 : 6}
      pathOptions={pathOptions}
      eventHandlers={handlers}
    >
      <Tooltip>
        Listing {listing.listing_id}
        {listing.paid_boost > 0 ? " · sponsored" : ""}
      </Tooltip>
    </CircleMarker>
  )
})

export function ListingMap({
  pins,
  membershipKey,
  selectedId,
  onSelect,
}: {
  pins: FrozenListing[]
  membershipKey: string
  selectedId: number | null
  onSelect: (id: number) => void
}) {
  const anchor = useMemo<LatLngExpression>(
    () => [ANCHOR.latitude, ANCHOR.longitude],
    []
  )
  const anchorOptions = useMemo<PathOptions>(
    () => ({
      color: "#9f2d2d",
      weight: 2,
      fillColor: "#9f2d2d",
      fillOpacity: 1,
    }),
    []
  )

  return (
    <MapContainer
      center={anchor}
      zoom={12}
      scrollWheelZoom
      className="h-full w-full"
      zoomControl
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url={TILES}
      />
      <TileTone />
      <MapCamera membershipKey={membershipKey} selectedId={selectedId} />
      <CircleMarker center={anchor} radius={5} pathOptions={anchorOptions}>
        <Tooltip permanent direction="top">
          South Station
        </Tooltip>
      </CircleMarker>
      {pins.map((listing) => (
        <ListingPin
          key={listing.listing_id}
          listing={listing}
          selected={listing.listing_id === selectedId}
          onSelect={onSelect}
        />
      ))}
      <SelectionPin selectedId={selectedId} />
    </MapContainer>
  )
}
