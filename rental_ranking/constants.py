"""Fixed study settings for the ranking pipeline."""

# Seed for the study-tier shuffle. The holdout split and both models use this
# same integer with their own RNGs. Every eligible Boston row stays in the
# catalog; the seed does not drop rows.
SEED = 581

# Boston rows with price, square feet, latitude, and longitude. The run stops
# when the eligible count is anything else.
EXPECTED_ELIGIBLE = 599

HOLDOUT_FRACTION = 0.30


def tier_counts(n_rows: int) -> tuple[int, int, int]:
    """Half unpaid, a quarter at each paid boost.

    Each paid tier is the nearest quarter, and a half rounds up, so the two
    paid tiers match. The unpaid tier takes the leftover rows.
    599 rows is 299 / 150 / 150. 200 rows is 100 / 50 / 50.
    """
    if n_rows < 1:
        raise ValueError(f"Catalog size must be positive, got {n_rows}.")
    paid = (n_rows + 2) // 4
    unpaid = n_rows - 2 * paid
    if unpaid < 0:
        raise RuntimeError(
            f"Paid tiers of {paid} do not fit in a catalog of {n_rows}."
        )
    return (unpaid, paid, paid)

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
