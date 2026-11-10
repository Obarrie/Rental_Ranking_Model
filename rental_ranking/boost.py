"""Smallest study boost B.

Rule, from the CSC 581 proposal: choose the smallest B > 0 such that every
boosted listing ranks strictly above the rank it would have with that
listing's tier set to 0. Other listings keep their assigned tiers. Scores
are base_utility + B * tier, highest first. Ties break toward the smaller
listing_id.

A smaller B would leave at least one boosted listing in the same position.
A larger B would swamp rent, commute, and size on the base-utility scale.
The rank inequality is strict, so if two scores tie at a boundary the stored
B is the next float64 value at which the rank test passes. B is frozen
before any model is fit.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

POSITIVE_LO = 0.0


class InfeasibleBoost(RuntimeError):
    """No B > 0 makes every boosted listing strictly improve its rank."""


@dataclass(frozen=True)
class Interval:
    lo: float
    hi: float
    lo_closed: bool
    hi_closed: bool

    def is_empty(self) -> bool:
        if self.lo < self.hi:
            return False
        if self.lo > self.hi:
            return True
        return not (self.lo_closed and self.hi_closed)

    def contains(self, value: float) -> bool:
        if value < self.lo or value > self.hi:
            return False
        if value == self.lo and not self.lo_closed:
            return False
        if value == self.hi and not self.hi_closed:
            return False
        return True


def _intersect(left: Interval, right: Interval) -> Interval | None:
    if left.lo > right.lo:
        lo, lo_closed = left.lo, left.lo_closed
    elif right.lo > left.lo:
        lo, lo_closed = right.lo, right.lo_closed
    else:
        lo = left.lo
        lo_closed = left.lo_closed and right.lo_closed

    if left.hi < right.hi:
        hi, hi_closed = left.hi, left.hi_closed
    elif right.hi < left.hi:
        hi, hi_closed = right.hi, right.hi_closed
    else:
        hi = left.hi
        hi_closed = left.hi_closed and right.hi_closed

    out = Interval(lo, hi, lo_closed, hi_closed)
    if out.is_empty():
        return None
    return out


def _ineq_interval(coef: float, rhs: float, closed: bool) -> Interval | None:
    """Solutions of coef * B > rhs, including equality when closed is true."""
    if coef > 0.0:
        bound = rhs / coef
        return Interval(bound, math.inf, closed, False)
    if coef < 0.0:
        bound = rhs / coef
        return Interval(-math.inf, bound, False, closed)
    if rhs < 0.0 or (rhs == 0.0 and closed):
        return Interval(-math.inf, math.inf, False, False)
    return None


def _merge(intervals: list[Interval]) -> list[Interval]:
    pieces = [iv for iv in intervals if not iv.is_empty()]
    if not pieces:
        return []
    pieces.sort(key=lambda iv: (iv.lo, not iv.lo_closed))
    merged: list[Interval] = [pieces[0]]
    for iv in pieces[1:]:
        last = merged[-1]
        touches = iv.lo < last.hi or (
            iv.lo == last.hi and (iv.lo_closed or last.hi_closed)
        )
        if not touches:
            merged.append(iv)
            continue
        if iv.hi > last.hi or (iv.hi == last.hi and iv.hi_closed and not last.hi_closed):
            merged[-1] = Interval(last.lo, iv.hi, last.lo_closed, iv.hi_closed)
        else:
            merged[-1] = Interval(last.lo, last.hi, last.lo_closed, last.hi_closed)
    return merged


def _intersect_merged(left: list[Interval], right: list[Interval]) -> list[Interval]:
    i = 0
    j = 0
    out: list[Interval] = []
    while i < len(left) and j < len(right):
        inter = _intersect(left[i], right[j])
        if inter is not None:
            out.append(inter)
        a = left[i]
        b = right[j]
        if a.hi < b.hi or (a.hi == b.hi and not a.hi_closed and b.hi_closed):
            i += 1
        elif b.hi < a.hi or (b.hi == a.hi and not b.hi_closed and a.hi_closed):
            j += 1
        else:
            i += 1
            j += 1
    return out


def _positive_clip(interval: Interval | None) -> Interval | None:
    if interval is None or interval.is_empty():
        return None
    return _intersect(interval, Interval(POSITIVE_LO, math.inf, False, False))


def _witness_interval(
    u_i: float,
    t_i: float,
    id_i: int,
    u_j: float,
    t_j: float,
    id_j: int,
) -> Interval | None:
    """B > 0 where j ranks above i with i's tier at 0, and i ranks above j with the boost."""
    # j's boosted score versus i's unboosted utility.
    without = _ineq_interval(float(t_j), float(u_i - u_j), id_j < id_i)
    # Both boosted: i passes j.
    with_boost = _ineq_interval(float(t_i - t_j), float(u_j - u_i), id_i < id_j)
    if without is None or with_boost is None:
        return None
    return _positive_clip(_intersect(without, with_boost))


def feasible_region(
    utility: np.ndarray,
    tier: np.ndarray,
    listing_ids: np.ndarray,
) -> list[Interval]:
    """B > 0 on which every boosted listing strictly improves its rank."""
    utility = np.asarray(utility, dtype=np.float64)
    tier = np.asarray(tier, dtype=np.float64)
    listing_ids = np.asarray(listing_ids)
    boosted = np.flatnonzero(tier > 0.0)
    if boosted.size == 0:
        return []
    per_listing: list[list[Interval]] = []
    for i in boosted:
        pieces: list[Interval] = []
        for j in range(len(utility)):
            if j == i:
                continue
            iv = _witness_interval(
                float(utility[i]),
                float(tier[i]),
                int(listing_ids[i]),
                float(utility[j]),
                float(tier[j]),
                int(listing_ids[j]),
            )
            if iv is not None and not iv.is_empty():
                pieces.append(iv)
        merged = _merge(pieces)
        if not merged:
            return []
        per_listing.append(merged)
    region = per_listing[0]
    for other in per_listing[1:]:
        region = _intersect_merged(region, other)
        if not region:
            return []
    return region


def is_feasible(
    utility: np.ndarray,
    tier: np.ndarray,
    listing_ids: np.ndarray,
    B: float,
) -> bool:
    """True when every boosted listing ranks strictly better than with its tier at 0."""
    if not math.isfinite(B) or B <= 0.0:
        return False
    utility = np.asarray(utility, dtype=np.float64)
    tier = np.asarray(tier, dtype=np.float64)
    listing_ids = np.asarray(listing_ids)
    scores = utility + float(B) * tier
    boosted = np.flatnonzero(tier > 0.0)
    if boosted.size == 0:
        return False
    for i in boosted:
        si = scores[i]
        ui = utility[i]
        idi = listing_ids[i]
        beats_with = (scores > si) | ((scores == si) & (listing_ids < idi))
        beats_without = (scores > ui) | ((scores == ui) & (listing_ids < idi))
        beats_with[i] = False
        beats_without[i] = False
        if int(np.count_nonzero(beats_with)) >= int(np.count_nonzero(beats_without)):
            return False
    return True


def smallest_b(
    utility: np.ndarray,
    tier: np.ndarray,
    listing_ids: np.ndarray,
) -> float:
    """Return the smallest B > 0 that meets the proposal's rank rule."""
    utility = np.asarray(utility, dtype=np.float64)
    tier = np.asarray(tier, dtype=np.int64)
    listing_ids = np.asarray(listing_ids, dtype=np.int64)
    if len(np.unique(listing_ids)) != len(listing_ids):
        raise ValueError("listing ids must be unique so ties have a total order")
    region = feasible_region(utility, tier.astype(np.float64), listing_ids)
    if not region:
        raise InfeasibleBoost(
            "No B > 0 makes every boosted listing rank strictly above the rank "
            "it would have with that listing's tier set to 0."
        )
    iv = region[0]
    candidate = iv.lo if iv.lo > 0.0 else 0.0
    if (not iv.lo_closed) or candidate == 0.0:
        candidate = float(np.nextafter(candidate, math.inf))
    limit = iv.hi
    for step in range(80):
        past_end = candidate > limit or (candidate == limit and not iv.hi_closed)
        if past_end or not math.isfinite(candidate):
            raise RuntimeError(
                f"Rank test did not pass inside the solved B interval "
                f"[{iv.lo}, {iv.hi}]."
            )
        if is_feasible(utility, tier, listing_ids, candidate):
            gap = candidate - (iv.lo if iv.lo > 0.0 else 0.0)
            allowed = 1e-7 * max(1.0, abs(iv.lo if math.isfinite(iv.lo) else 1.0))
            if gap > allowed + 1e-9:
                raise RuntimeError(
                    f"First feasible B {candidate} is far from the solved boundary {iv.lo}."
                )
            return float(candidate)
        if step >= 8:
            nudge = max(abs(iv.lo) if math.isfinite(iv.lo) else 1.0, 1.0) * 1e-12
            candidate = candidate + nudge
        else:
            candidate = float(np.nextafter(candidate, math.inf))
    raise RuntimeError("Failed to locate a feasible B on the solved interval.")


def ranks(scores: np.ndarray, listing_ids: np.ndarray) -> np.ndarray:
    """0 is best. Higher score ranks first. Smaller listing_id wins a tie."""
    scores = np.asarray(scores, dtype=np.float64)
    listing_ids = np.asarray(listing_ids)
    order = np.lexsort((listing_ids, -scores))
    out = np.empty(len(scores), dtype=np.int64)
    out[order] = np.arange(len(scores), dtype=np.int64)
    return out
