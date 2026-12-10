"use client"

import dynamic from "next/dynamic"
import {
  memo,
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react"

import { AppearanceToggle } from "@/components/appearance-toggle"
import { ListingCard } from "@/components/listing-card"
import { SharePrompt } from "@/components/share-prompt"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Slider } from "@/components/ui/slider"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"
import { ANCHOR, LISTINGS, MODEL_B, MODEL_COMMIT } from "@/lib/listings"
import { applyPile } from "@/lib/pile"
import { EVEN_WEIGHTS, formatCents, isEvenWeights, scoreListing } from "@/lib/score"
import { REFERENCE_LEAVE_TIME, trafficFactor } from "@/lib/traffic"
import type { BedFilter, ScoredListing, SortKey, Weights } from "@/lib/types"

const ListingMap = dynamic(
  () => import("@/components/listing-map").then((mod) => mod.ListingMap),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-full items-center justify-center bg-muted text-sm text-muted-foreground">
        Loading the map
      </div>
    ),
  }
)

const QuietMap = memo(function QuietMap({
  pins,
  membershipKey,
  selectedId,
  onSelect,
}: {
  pins: (typeof LISTINGS)[number][]
  membershipKey: string
  selectedId: number | null
  onSelect: (id: number) => void
}) {
  return (
    <ListingMap
      pins={pins}
      membershipKey={membershipKey}
      selectedId={selectedId}
      onSelect={onSelect}
    />
  )
})

function orderLine(
  pile: { listing_id: number; score: number }[],
  sort: SortKey,
  evenModel: boolean,
  emptyBecause: string | null
) {
  if (emptyBecause) {
    return `Nothing is left in the pile. ${emptyBecause[0]!.toUpperCase()}${emptyBecause.slice(1)} emptied it. Scores of the rows that were removed are unchanged.`
  }
  const lead = pile[0]!
  const name = `Listing ${lead.listing_id}`
  if (sort === "price") {
    return `${name} is first because the pile is ordered by rent, low to high. Scores stay the weighted model lines.`
  }
  if (sort === "size") {
    return `${name} is first because the pile is ordered by size, large to small. Scores stay the weighted model lines.`
  }
  if (sort === "commute") {
    return `${name} is first because the pile is ordered by commute, short to long. Scores stay the weighted model lines.`
  }
  const next = pile[1]
  const gap = next ? lead.score - next.score : null
  const meaning = evenModel
    ? "Weights are even and the leave time is the stored hour, so each score is the model score."
    : "Each weight scales that listing’s fitted line. The baseline does not move."
  return gap === null
    ? `${name} is the only row. ${meaning}`
    : `${name} leads by ${formatCents(gap)} points. ${meaning}`
}

export function RankingScreen() {
  const [weights, setWeights] = useState<Weights>(EVEN_WEIGHTS)
  const weightsRef = useRef(weights)
  const weightFrame = useRef(0)
  const listRef = useRef<HTMLDivElement>(null)
  const scrollLock = useRef({ list: 0, page: 0 })
  const [leaveTime, setLeaveTime] = useState(REFERENCE_LEAVE_TIME)
  const [beds, setBeds] = useState<BedFilter>("any")
  const [maxRentText, setMaxRentText] = useState("")
  const [sort, setSort] = useState<SortKey>("score")
  const [selectedId, setSelectedId] = useState<number | null>(null)
  // While a weight slider is down, keep the current row order. Reordering
  // all 200 cards on every tick is what made the thumb feel stuck.
  const [weightsLocked, setWeightsLocked] = useState(false)
  const lockedIds = useRef<number[] | null>(null)
  const pileIdsRef = useRef<number[]>([])
  const sortRef = useRef(sort)
  sortRef.current = sort

  const factor = trafficFactor(leaveTime)
  const maxRent = useMemo(() => {
    if (maxRentText.trim() === "") return null
    const value = Number(maxRentText)
    return Number.isFinite(value) ? value : null
  }, [maxRentText])

  const scored = useMemo(
    () => LISTINGS.map((listing) => scoreListing(listing, weights, factor)),
    [weights, factor]
  )
  const { pile, emptyBecause } = useMemo(() => {
    const next = applyPile(scored, { beds, maxRent, sort })
    if (!weightsLocked || !lockedIds.current) return next
    const byId = new Map(next.pile.map((row) => [row.listing_id, row]))
    const ordered: ScoredListing[] = []
    const seen = new Set<number>()
    for (const id of lockedIds.current) {
      const row = byId.get(id)
      if (!row) continue
      ordered.push(row)
      seen.add(id)
    }
    for (const row of next.pile) {
      if (!seen.has(row.listing_id)) ordered.push(row)
    }
    return { pile: ordered, emptyBecause: next.emptyBecause }
  }, [scored, beds, maxRent, sort, weightsLocked])
  pileIdsRef.current = pile.map((row) => row.listing_id)

  useLayoutEffect(() => {
    const list = listRef.current
    if (list) list.scrollTop = scrollLock.current.list
    if (window.scrollY !== scrollLock.current.page) {
      window.scrollTo(0, scrollLock.current.page)
    }
  }, [weights])
  const evenModel = isEvenWeights(weights) && factor === 1
  const line = orderLine(pile, sort, evenModel, emptyBecause)

  const membershipKey = useMemo(() => {
    const ids = pile.map((row) => row.listing_id)
    ids.sort((a, b) => a - b)
    return ids.join(",")
  }, [pile])

  const pins = useMemo(() => {
    const ids = new Set(membershipKey.length === 0 ? [] : membershipKey.split(",").map(Number))
    return LISTINGS.filter((listing) => ids.has(listing.listing_id)).sort(
      (a, b) => a.listing_id - b.listing_id
    )
  }, [membershipKey])

  const onSelect = useCallback((id: number) => {
    setSelectedId((current) => (current === id ? null : id))
  }, [])

  const setWeight = useCallback((key: keyof Weights, value: number) => {
    const list = listRef.current
    scrollLock.current = {
      list: list?.scrollTop ?? scrollLock.current.list,
      page: window.scrollY,
    }
    if (sortRef.current === "score" && !lockedIds.current) {
      lockedIds.current = pileIdsRef.current.slice()
      setWeightsLocked(true)
    }
    weightsRef.current = { ...weightsRef.current, [key]: value }
    if (weightFrame.current) return
    weightFrame.current = window.setTimeout(() => {
      weightFrame.current = 0
      setWeights({ ...weightsRef.current })
    }, 40)
  }, [])

  const releaseWeight = useCallback(() => {
    if (weightFrame.current) {
      window.clearTimeout(weightFrame.current)
      weightFrame.current = 0
    }
    lockedIds.current = null
    setWeights({ ...weightsRef.current })
    setWeightsLocked(false)
  }, [])

  return (
    <div className="flex h-dvh flex-col bg-background text-foreground">
      <header className="flex items-start justify-between gap-4 border-b border-border px-4 py-3 sm:px-6">
        <div>
          <p className="text-xs tracking-[0.16em] text-muted-foreground uppercase">
            Boston · {ANCHOR.name}
          </p>
          <h1 className="font-display text-2xl tracking-tight">Rental ranking</h1>
          <p className="mt-1 max-w-xl text-sm text-muted-foreground">
            {LISTINGS.length} frozen listings. Scores are the fitted baseline
            plus the size, rent, commute, and paid lines. Model{" "}
            <span className="tabular-nums">{MODEL_COMMIT.slice(0, 7)}</span>.
            B is <span className="tabular-nums">{MODEL_B.toFixed(2)}</span>.
          </p>
        </div>
        <AppearanceToggle />
      </header>

      <section className="max-h-[48dvh] shrink-0 overflow-y-auto border-b border-border px-4 py-3 sm:px-6 lg:max-h-none">
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <WeightSlider
            id="weight-size"
            label="Size"
            hint="Scales the fitted size line."
            value={weights.size}
            onChange={(value) => setWeight("size", value)}
            onCommit={releaseWeight}
          />
          <WeightSlider
            id="weight-rent"
            label="Rent"
            hint="Scales the fitted rent line. The line is already signed."
            value={weights.rent}
            onChange={(value) => setWeight("rent", value)}
            onCommit={releaseWeight}
          />
          <WeightSlider
            id="weight-commute"
            label="Commute"
            hint="Scales the fitted commute line."
            value={weights.commute}
            onChange={(value) => setWeight("commute", value)}
            onCommit={releaseWeight}
          />
          <WeightSlider
            id="weight-paid"
            label="Paid"
            hint="Scales the fitted paid line. Tier 0 is zero."
            value={weights.paid}
            onChange={(value) => setWeight("paid", value)}
            onCommit={releaseWeight}
          />
        </div>

        <div className="mt-4 grid gap-4 lg:grid-cols-[16rem_minmax(0,1fr)]">
          <div className="flex flex-col gap-2">
            <Label htmlFor="leave-time">When you usually leave</Label>
            <Input
              id="leave-time"
              type="time"
              value={leaveTime}
              onChange={(event) => setLeaveTime(event.target.value || REFERENCE_LEAVE_TIME)}
            />
            <p className="text-xs leading-snug text-muted-foreground">
              The model stored the 10:00 trip. This hour uses traffic factor{" "}
              {factor.toFixed(2)}, from a fixed table, not a live map.
            </p>
          </div>
          <div className="rounded-lg border border-border px-3 py-2.5">
            <SharePrompt />
          </div>
        </div>

        {/*
          Bedrooms, the rent cap, and sort stay on the first screen.
          They decide which rows are in the pile. They do not rescore.
          frozen_listings.json has no bathroom count, so there is no
          bathrooms control and no invented bath numbers.
        */}
        <div className="mt-4 grid gap-4 border-t border-border pt-4 lg:grid-cols-3">
          <div className="flex flex-col gap-2">
            <p id="bedrooms-label" className="text-sm font-medium">
              Bedrooms
            </p>
            <ToggleGroup
              type="single"
              variant="outline"
              size="sm"
              spacing={0}
              className="flex-wrap"
              aria-labelledby="bedrooms-label"
              value={beds === "any" ? "any" : String(beds)}
              onValueChange={(value) => {
                if (!value) return
                setBeds(value === "any" ? "any" : (Number(value) as BedFilter))
              }}
            >
              <ToggleGroupItem value="any">Any</ToggleGroupItem>
              <ToggleGroupItem value="0">Studio</ToggleGroupItem>
              <ToggleGroupItem value="1">1</ToggleGroupItem>
              <ToggleGroupItem value="2">2</ToggleGroupItem>
              <ToggleGroupItem value="3">3</ToggleGroupItem>
              <ToggleGroupItem value="4">4</ToggleGroupItem>
              <ToggleGroupItem value="5">5</ToggleGroupItem>
            </ToggleGroup>
          </div>
          <div className="flex flex-col gap-2">
            <Label htmlFor="max-rent">Max rent</Label>
            <div className="flex items-center gap-2">
              <Input
                id="max-rent"
                type="number"
                inputMode="numeric"
                min={0}
                step={50}
                placeholder="No cap"
                value={maxRentText}
                onChange={(event) => setMaxRentText(event.target.value)}
              />
              {maxRentText !== "" ? (
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => setMaxRentText("")}
                >
                  Clear
                </Button>
              ) : null}
            </div>
            <p className="text-xs leading-snug text-muted-foreground">
              Drops listings above this. Scores of the ones left do not change.
            </p>
          </div>
          <div className="flex flex-col gap-2">
            <p id="sort-label" className="text-sm font-medium">
              Sort
            </p>
            <ToggleGroup
              type="single"
              variant="outline"
              size="sm"
              spacing={0}
              aria-labelledby="sort-label"
              value={sort}
              onValueChange={(value) => {
                if (
                  value === "score" ||
                  value === "price" ||
                  value === "size" ||
                  value === "commute"
                ) {
                  lockedIds.current = null
                  setWeightsLocked(false)
                  setSort(value)
                }
              }}
            >
              <ToggleGroupItem value="score">Score</ToggleGroupItem>
              <ToggleGroupItem value="price">Price</ToggleGroupItem>
              <ToggleGroupItem value="size">Size</ToggleGroupItem>
              <ToggleGroupItem value="commute">Commute</ToggleGroupItem>
            </ToggleGroup>
          </div>
        </div>
      </section>

      <p className="h-16 overflow-hidden border-b border-border px-4 py-2 text-sm leading-snug sm:px-6">
        {line}
      </p>

      <div className="grid min-h-0 flex-1 lg:grid-cols-[minmax(22rem,34rem)_minmax(0,1fr)]">
        <div
          ref={listRef}
          data-list-scroll
          className="min-h-[42vh] [overflow-anchor:none] lg:min-h-0 lg:overflow-y-auto"
        >
          {pile.length === 0 ? (
            <p className="px-4 py-8 text-sm text-muted-foreground sm:px-6">
              The pile is empty because of {emptyBecause}. Change that control
              to bring listings back. The model scores are still on the rows
              that were filtered out.
            </p>
          ) : (
            <ol className="relative [overflow-anchor:none]">
              {pile.map((listing) => (
                <ListingRow
                  key={listing.listing_id}
                  listing={listing}
                  selected={listing.listing_id === selectedId}
                  onSelect={onSelect}
                />
              ))}
            </ol>
          )}
        </div>
        <div className="h-[48vh] min-h-0 border-t border-border lg:h-auto lg:border-t-0 lg:border-l">
          <QuietMap
            pins={pins}
            membershipKey={membershipKey}
            selectedId={selectedId}
            onSelect={onSelect}
          />
        </div>
      </div>
    </div>
  )
}

const ListingRow = memo(function ListingRow({
  listing,
  selected,
  onSelect,
}: {
  listing: ScoredListing
  selected: boolean
  onSelect: (id: number) => void
}) {
  return (
    <ListingCard
      listing={listing}
      selected={selected}
      onSelect={onSelect}
    />
  )
})

function WeightSlider({
  id,
  label,
  hint,
  value,
  onChange,
  onCommit,
}: {
  id: string
  label: string
  hint: string
  value: number
  onChange: (value: number) => void
  onCommit: () => void
}) {
  const [local, setLocal] = useState(value)
  const dragging = useRef(false)

  useEffect(() => {
    if (!dragging.current) setLocal(value)
  }, [value])

  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-baseline justify-between gap-3">
        <span id={`${id}-label`} className="text-sm font-medium">
          {label}
        </span>
        <span className="text-sm tabular-nums">{local.toFixed(2)}</span>
      </div>
      <Slider
        id={id}
        min={0}
        max={2}
        step={0.01}
        value={[local]}
        onValueChange={(next) => {
          const weight = next[0]
          if (weight === undefined) return
          dragging.current = true
          setLocal(weight)
          onChange(weight)
        }}
        onValueCommit={() => {
          dragging.current = false
          onCommit()
        }}
        aria-labelledby={`${id}-label`}
      />
      <p className="text-xs leading-snug text-muted-foreground">{hint}</p>
    </div>
  )
}
