"""Download the UCI 100K file and freeze the Boston catalog."""

from __future__ import annotations

import urllib.error
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from rental_ranking.boost import smallest_b
from rental_ranking.commute import commute_minutes
from rental_ranking.constants import (
    CATALOG_SIZE,
    CSV_NAME,
    INNER_7Z_NAME,
    PAID_BOOST_SOURCE,
    SEED,
    TIER_COUNTS,
    UCI_ZIP_URL,
)

DOWNLOAD_BLOCKED = (
    "The UCI Apartments for Rent Classified 100K file could not be downloaded "
    "from archive.ics.uci.edu. The pipeline stopped. No listings were invented."
)


class DatasetUnavailable(RuntimeError):
    """The public 100K file could not be obtained."""


def _download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(url, headers={"User-Agent": "csc581-ranking-pipeline"})
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            status = getattr(response, "status", 200)
            if status != 200:
                raise DatasetUnavailable(f"{DOWNLOAD_BLOCKED} HTTP {status}.")
            payload = response.read()
    except urllib.error.URLError as exc:
        raise DatasetUnavailable(f"{DOWNLOAD_BLOCKED} {exc}.") from exc
    except TimeoutError as exc:
        raise DatasetUnavailable(f"{DOWNLOAD_BLOCKED} {exc}.") from exc
    if len(payload) < 1000 or not payload.startswith(b"PK"):
        raise DatasetUnavailable(
            f"{DOWNLOAD_BLOCKED} The response was not the UCI zip archive."
        )
    dest.write_bytes(payload)


def _extract_csv(zip_path: Path, dest_csv: Path) -> None:
    dest_csv.parent.mkdir(parents=True, exist_ok=True)
    seven = dest_csv.parent / INNER_7Z_NAME
    try:
        with zipfile.ZipFile(zip_path) as archive:
            archive.extract(INNER_7Z_NAME, path=dest_csv.parent)
    except (zipfile.BadZipFile, KeyError) as exc:
        raise DatasetUnavailable(
            f"{DOWNLOAD_BLOCKED} The zip did not contain {INNER_7Z_NAME} ({exc})."
        ) from exc
    try:
        import py7zr
    except ImportError as exc:
        raise DatasetUnavailable(
            "py7zr is required to unpack the UCI 100K archive. "
            "Install requirements.txt and rerun. No listings were invented."
        ) from exc
    try:
        with py7zr.SevenZipFile(seven, mode="r") as archive:
            archive.extract(path=dest_csv.parent, targets=[CSV_NAME])
    except Exception as exc:
        raise DatasetUnavailable(
            f"{DOWNLOAD_BLOCKED} Could not unpack {INNER_7Z_NAME} ({exc})."
        ) from exc
    finally:
        if seven.exists():
            seven.unlink()
    if not dest_csv.exists() or dest_csv.stat().st_size < 1_000_000:
        raise DatasetUnavailable(
            f"{DOWNLOAD_BLOCKED} {CSV_NAME} was missing after extraction."
        )


def ensure_source_csv(raw_dir: Path) -> Path:
    """Return the semicolon-delimited 100K csv, downloading it if needed."""
    dest = raw_dir / CSV_NAME
    if dest.exists() and dest.stat().st_size > 50_000_000:
        header = dest.read_bytes()[:80]
        if header.startswith(b"id;"):
            return dest
    zip_path = raw_dir / "apartment_for_rent_classified.zip"
    try:
        _download(UCI_ZIP_URL, zip_path)
        _extract_csv(zip_path, dest)
    except DatasetUnavailable:
        raise
    except Exception as exc:
        raise DatasetUnavailable(f"{DOWNLOAD_BLOCKED} {exc}.") from exc
    header = dest.read_bytes()[:80]
    if not header.startswith(b"id;"):
        raise DatasetUnavailable(
            "The downloaded table is not the semicolon-delimited 100K file "
            "(header does not start with 'id;'). Stopping. No listings were invented."
        )
    return dest


def _missing_mask(series: pd.Series) -> pd.Series:
    text = series.astype("string").str.strip().str.lower()
    return series.isna() | text.isna() | text.isin({"", "null", "none", "nan"})


def load_eligible(csv_path: Path) -> pd.DataFrame:
    """Boston, MA rows with coordinates, rent, and square feet.

    Featured, sponsored, and promoted flags are not read. Paid tiers are
    assigned later and are not taken from this file.
    """
    # The classified text is not valid UTF-8 (Windows-1252 punctuation).
    frame = pd.read_csv(
        csv_path,
        sep=";",
        encoding="latin-1",
        usecols=[
            "id",
            "price",
            "square_feet",
            "bedrooms",
            "cityname",
            "state",
            "latitude",
            "longitude",
        ],
        dtype={"id": "string", "cityname": "string", "state": "string"},
        low_memory=False,
    )
    city = frame["cityname"].fillna("").str.strip().str.casefold()
    state = frame["state"].fillna("").str.strip().str.upper()
    boston = frame.loc[(city == "boston") & (state == "MA")].copy()
    for column in ("latitude", "longitude", "price", "square_feet"):
        boston = boston.loc[~_missing_mask(boston[column])].copy()
        boston[column] = pd.to_numeric(boston[column], errors="coerce")
    boston = boston.dropna(subset=["latitude", "longitude", "price", "square_feet"])
    boston = boston[np.isfinite(boston[["latitude", "longitude", "price", "square_feet"]]).all(axis=1)]
    boston["listing_id"] = pd.to_numeric(boston["id"].str.strip(), errors="coerce")
    boston = boston.dropna(subset=["listing_id"])
    boston["listing_id"] = boston["listing_id"].astype(np.int64)
    boston["rent"] = boston["price"].astype(np.float64)
    boston["size_sqft"] = boston["square_feet"].astype(np.float64)
    boston["latitude"] = boston["latitude"].astype(np.float64)
    boston["longitude"] = boston["longitude"].astype(np.float64)
    beds = pd.to_numeric(boston["bedrooms"], errors="coerce")
    boston["beds"] = beds.astype(np.float64)
    boston = boston.drop_duplicates(subset=["listing_id"], keep="first")
    columns = ["listing_id", "rent", "size_sqft", "latitude", "longitude", "beds"]
    return (
        boston[columns]
        .sort_values("listing_id")
        .reset_index(drop=True)
    )


def zscore(values: np.ndarray) -> np.ndarray:
    """Population z-score: mean 0 and standard deviation 1 on this catalog."""
    values = np.asarray(values, dtype=np.float64)
    center = float(values.mean())
    scale = float(values.std(ddof=0))
    if not np.isfinite(scale) or scale == 0.0:
        raise RuntimeError("Cannot z-score a constant column.")
    return (values - center) / scale


def assign_tiers(n_rows: int, rng: np.random.Generator) -> np.ndarray:
    n0, n1, n2 = TIER_COUNTS
    if n0 + n1 + n2 != n_rows:
        raise RuntimeError(
            f"Tier counts {TIER_COUNTS} do not add up to the catalog size {n_rows}."
        )
    tiers = np.array([0] * n0 + [1] * n1 + [2] * n2, dtype=np.int64)
    rng.shuffle(tiers)
    return tiers


def sample_catalog(eligible: pd.DataFrame, seed: int = SEED) -> pd.DataFrame:
    """Sample, freeze commute, assign tiers, choose B, and write the label."""
    if len(eligible) < CATALOG_SIZE:
        raise DatasetUnavailable(
            f"The 100K file has {len(eligible)} Boston, MA rows with coordinates, "
            f"rent, and square feet, which is fewer than {CATALOG_SIZE}. "
            "Stopping. No listings were invented."
        )
    rng = np.random.default_rng(seed)
    # choice draws the sample; the next draws on this same generator shuffle tiers.
    picked = np.sort(rng.choice(len(eligible), size=CATALOG_SIZE, replace=False))
    catalog = eligible.iloc[picked].reset_index(drop=True).copy()
    catalog["commute_min"] = commute_minutes(
        catalog["latitude"].to_numpy(),
        catalog["longitude"].to_numpy(),
    )
    catalog["paid_boost"] = assign_tiers(len(catalog), rng)
    catalog["paid_boost_source"] = PAID_BOOST_SOURCE
    z_size = zscore(catalog["size_sqft"].to_numpy())
    z_rent = zscore(catalog["rent"].to_numpy())
    z_commute = zscore(catalog["commute_min"].to_numpy())
    catalog["base_utility"] = z_size - z_rent - z_commute
    B = smallest_b(
        catalog["base_utility"].to_numpy(),
        catalog["paid_boost"].to_numpy(),
        catalog["listing_id"].to_numpy(),
    )
    catalog["B"] = B
    catalog["injected_points"] = B * catalog["paid_boost"].to_numpy(dtype=np.float64)
    catalog["label"] = catalog["base_utility"] + catalog["injected_points"]
    return catalog


def build_catalog(csv_path: Path, seed: int = SEED) -> pd.DataFrame:
    return sample_catalog(load_eligible(csv_path), seed=seed)
