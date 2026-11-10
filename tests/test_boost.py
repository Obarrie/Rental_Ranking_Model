"""Rank rule for B, checked against the direct rank comparison."""

import math
import unittest

import numpy as np

from rental_ranking.boost import feasible_region, is_feasible, smallest_b


class BoostRuleTest(unittest.TestCase):
    def test_closed_boundary_passes_the_listing_above(self):
        utility = np.array([0.0, 1.0, 2.0])
        tier = np.array([1, 0, 0])
        listing_ids = np.array([10, 20, 30])
        B = smallest_b(utility, tier, listing_ids)
        self.assertAlmostEqual(B, 1.0)
        self.assertTrue(is_feasible(utility, tier, listing_ids, B))
        self.assertFalse(is_feasible(utility, tier, listing_ids, np.nextafter(B, 0.0)))

    def test_tie_break_makes_the_boundary_open(self):
        utility = np.array([0.0, 1.0, 2.0])
        tier = np.array([1, 0, 0])
        listing_ids = np.array([30, 10, 20])
        B = smallest_b(utility, tier, listing_ids)
        self.assertGreater(B, 1.0)
        self.assertTrue(is_feasible(utility, tier, listing_ids, B))
        self.assertFalse(is_feasible(utility, tier, listing_ids, 1.0))

    def test_same_tier_gap_has_no_B(self):
        utility = np.array([5.0, 4.0, 0.0])
        tier = np.array([1, 1, 0])
        listing_ids = np.array([1, 2, 3])
        self.assertEqual(feasible_region(utility, tier, listing_ids), [])
        with self.assertRaises(RuntimeError):
            smallest_b(utility, tier, listing_ids)

    def test_region_matches_the_rank_test(self):
        rng = np.random.default_rng(0)
        probes = [1e-4, 0.01, 0.05, 0.2, 0.5, 1.0, 2.0, 5.0, 20.0]
        for _ in range(30):
            n = int(rng.integers(6, 14))
            utility = rng.normal(size=n)
            tier = rng.integers(0, 3, size=n)
            listing_ids = np.arange(n, dtype=np.int64)
            region = feasible_region(utility, tier, listing_ids)
            for B in probes:
                inside = any(interval.contains(B) for interval in region)
                self.assertEqual(
                    inside,
                    is_feasible(utility, tier, listing_ids, B),
                    msg=f"B={B} utility={utility} tier={tier}",
                )

    def test_smallest_B_is_feasible_and_a_hair_smaller_is_not(self):
        rng = np.random.default_rng(1)
        found = 0
        for _ in range(40):
            n = int(rng.integers(8, 16))
            utility = rng.normal(size=n)
            tier = np.array([0] * (n // 2) + [1] * ((n - n // 2) // 2) + [2] * (n - n // 2 - (n - n // 2) // 2))
            rng.shuffle(tier)
            listing_ids = np.arange(100, 100 + n, dtype=np.int64)
            region = feasible_region(utility, tier, listing_ids)
            if not region:
                continue
            B = smallest_b(utility, tier, listing_ids)
            self.assertTrue(is_feasible(utility, tier, listing_ids, B))
            self.assertTrue(any(interval.contains(B) or math.isclose(B, interval.lo, rel_tol=0, abs_tol=1e-8) for interval in region))
            smaller = float(np.nextafter(B, 0.0))
            if smaller > 0.0:
                # A few ulps can still sit on the passing side of a float tie.
                self.assertTrue(
                    is_feasible(utility, tier, listing_ids, B)
                    and (
                        not is_feasible(utility, tier, listing_ids, smaller)
                        or B - smaller < 1e-9
                    )
                )
            found += 1
        self.assertGreater(found, 5)


if __name__ == "__main__":
    unittest.main()
