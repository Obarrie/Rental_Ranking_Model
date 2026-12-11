"""Z-scores, commute minutes, and the centered boost shape."""

import unittest

import numpy as np

from rental_ranking.catalog import zscore
from rental_ranking.commute import commute_minutes, haversine_km
from rental_ranking.constants import SOUTH_STATION_LAT, SOUTH_STATION_LON, tier_counts
from rental_ranking.modeling import center_boost_shape, display_total, prediction_from_terms


class CatalogMathTest(unittest.TestCase):
    def test_tier_shares_match_on_the_full_catalog_and_the_old_sample(self):
        self.assertEqual(tier_counts(599), (299, 150, 150))
        self.assertEqual(tier_counts(200), (100, 50, 50))
        unpaid, low, high = tier_counts(599)
        self.assertEqual(low, high)
        self.assertEqual(unpaid + low + high, 599)

    def test_zscore_is_mean_zero_and_unit_std(self):
        values = np.array([2.0, 4.0, 6.0, 8.0])
        scored = zscore(values)
        self.assertAlmostEqual(float(scored.mean()), 0.0)
        self.assertAlmostEqual(float(scored.std(ddof=0)), 1.0)

    def test_commute_is_zero_at_the_anchor_and_positive_away_from_it(self):
        at_anchor = commute_minutes(
            np.array([SOUTH_STATION_LAT]),
            np.array([SOUTH_STATION_LON]),
        )
        self.assertAlmostEqual(float(at_anchor[0]), 0.0, places=6)
        # Back Bay is west of South Station, about 1.7 km in a straight line.
        back_bay_km = float(
            haversine_km(np.array([42.34735]), np.array([-71.075727]))[0]
        )
        self.assertGreater(back_bay_km, 1.4)
        self.assertLess(back_bay_km, 2.2)
        minutes = float(commute_minutes(np.array([42.34735]), np.array([-71.075727]))[0])
        self.assertGreater(minutes, 0.0)

    def test_centering_the_boost_keeps_the_prediction(self):
        terms = np.array(
            [
                [0.2, -0.1, 0.4, 0.5],
                [-0.3, 0.2, -0.2, 1.5],
                [0.0, 0.0, 0.1, 0.25],
            ]
        )
        intercept = 0.7
        f0 = 0.25
        chips = center_boost_shape(terms, intercept, f0)
        self.assertAlmostEqual(float(chips["points_paid_boost"][2]), 0.0)
        self.assertTrue(np.allclose(display_total(chips), prediction_from_terms(terms, intercept)))
        self.assertTrue(
            np.allclose(
                chips["points_paid_boost"],
                terms[:, 3] - f0,
            )
        )
        self.assertTrue(np.allclose(chips["baseline"], intercept + f0))


if __name__ == "__main__":
    unittest.main()
