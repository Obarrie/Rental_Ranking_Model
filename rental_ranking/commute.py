"""One-shot commute minutes to South Station.

Ranking does not call a travel service. Minutes are a frozen function of
coordinates: great-circle distance, a dense-city circuity factor, and a
fixed effective transit speed.
"""

from __future__ import annotations

import numpy as np

from rental_ranking.constants import (
    COMMUTE_CIRCUITY,
    COMMUTE_SPEED_KMH,
    EARTH_RADIUS_KM,
    SOUTH_STATION_LAT,
    SOUTH_STATION_LON,
)


def haversine_km(
    lat: np.ndarray,
    lon: np.ndarray,
    anchor_lat: float = SOUTH_STATION_LAT,
    anchor_lon: float = SOUTH_STATION_LON,
) -> np.ndarray:
    lat = np.asarray(lat, dtype=np.float64)
    lon = np.asarray(lon, dtype=np.float64)
    phi1 = np.radians(lat)
    phi2 = np.radians(anchor_lat)
    dphi = np.radians(anchor_lat - lat)
    dlmb = np.radians(anchor_lon - lon)
    a = np.sin(dphi / 2.0) ** 2 + np.cos(phi1) * np.cos(phi2) * np.sin(dlmb / 2.0) ** 2
    a = np.clip(a, 0.0, 1.0)
    return EARTH_RADIUS_KM * 2.0 * np.arctan2(np.sqrt(a), np.sqrt(1.0 - a))


def commute_minutes(
    lat: np.ndarray,
    lon: np.ndarray,
    anchor_lat: float = SOUTH_STATION_LAT,
    anchor_lon: float = SOUTH_STATION_LON,
) -> np.ndarray:
    distance_km = haversine_km(lat, lon, anchor_lat, anchor_lon)
    return distance_km * COMMUTE_CIRCUITY / COMMUTE_SPEED_KMH * 60.0
