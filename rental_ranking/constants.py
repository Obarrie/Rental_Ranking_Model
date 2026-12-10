"""Fixed study settings for the ranking pipeline."""

# One stream for the 200-row draw and the tier assignment. The holdout split
# and both models use this same integer with their own RNGs.
SEED = 581

CATALOG_SIZE = 200
HOLDOUT_FRACTION = 0.30
TIER_COUNTS = (100, 50, 50)  # tier 0, tier 1, tier 2

# MBTA South Station (stop place-sstat).
SOUTH_STATION_NAME = "South Station, Boston"
SOUTH_STATION_LAT = 42.352271
SOUTH_STATION_LON = -71.055242

# Straight-line kilometers times circuity, divided by a frozen effective
# urban transit speed. z(commute) is unchanged by a positive rescaling;
# the stored column is still minutes.
EARTH_RADIUS_KM = 6371.0088
COMMUTE_CIRCUITY = 1.4
COMMUTE_SPEED_KMH = 15.0

FEATURE_NAMES = ("rent", "commute_min", "size_sqft", "paid_boost")
# rent decreasing, commute decreasing, size unconstrained, paid tier increasing.
MONOTONE_CONSTRAINTS = (-1, -1, 0, 1)

M4_TOLERANCE_FACTOR = 0.05
R2_BUG_GATE = 0.95
N_WEIGHT_VECTORS = 20

# A pairwise increase smaller than this is treated as numeric dust.
MONOTONE_TOLERANCE = 1e-5
# Chip identity and term additivity.
IDENTITY_TOLERANCE = 1e-8

UCI_ZIP_URL = (
    "https://archive.ics.uci.edu/static/public/555/apartment+for+rent+classified.zip"
)
INNER_7Z_NAME = "apartments_for_rent_classified_100K.7z"
CSV_NAME = "apartments_for_rent_classified_100K.csv"

PAID_BOOST_SOURCE = "study_injected"
