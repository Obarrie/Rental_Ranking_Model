"""EBM and monotonic LightGBM fits, plus the display basis for the paid chip."""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
from interpret.glassbox import ExplainableBoostingRegressor
from lightgbm import LGBMRegressor
from sklearn.model_selection import train_test_split

from rental_ranking.constants import (
    FEATURE_NAMES,
    HOLDOUT_FRACTION,
    IDENTITY_TOLERANCE,
    MONOTONE_CONSTRAINTS,
    SEED,
)


@dataclass
class Split:
    train_index: np.ndarray
    holdout_index: np.ndarray


@dataclass
class FittedModels:
    ebm: ExplainableBoostingRegressor
    lightgbm: LGBMRegressor
    ebm_seconds: float
    lightgbm_seconds: float


def feature_matrix(frame) -> np.ndarray:
    return frame.loc[:, list(FEATURE_NAMES)].to_numpy(dtype=np.float64)


def holdout_split(paid_boost: np.ndarray, seed: int = SEED) -> Split:
    index = np.arange(len(paid_boost))
    train_index, holdout_index = train_test_split(
        index,
        test_size=HOLDOUT_FRACTION,
        random_state=seed,
        stratify=np.asarray(paid_boost),
    )
    return Split(
        train_index=np.sort(np.asarray(train_index, dtype=np.int64)),
        holdout_index=np.sort(np.asarray(holdout_index, dtype=np.int64)),
    )


def _ebm() -> ExplainableBoostingRegressor:
    # Interactions off: one shape per feature. Validation is off so the
    # holdout defined above is the only split. outer_bags=1 trains on every
    # training row. Monotone directions are applied while boosting.
    return ExplainableBoostingRegressor(
        interactions=0,
        monotone_constraints=list(MONOTONE_CONSTRAINTS),
        feature_names=list(FEATURE_NAMES),
        outer_bags=1,
        validation_size=0,
        learning_rate=0.01,
        max_rounds=5000,
        min_samples_leaf=1,
        max_bins=1024,
        smoothing_rounds=0,
        # 0 turns early stopping off. The holdout split above is the only
        # check; an inner validation slice would leave the additive label underfit.
        early_stopping_rounds=0,
        random_state=SEED,
        n_jobs=1,
    )


def _lightgbm() -> LGBMRegressor:
    return LGBMRegressor(
        objective="regression",
        n_estimators=800,
        learning_rate=0.05,
        num_leaves=31,
        min_child_samples=5,
        monotone_constraints=list(MONOTONE_CONSTRAINTS),
        monotone_constraints_method="advanced",
        random_state=SEED,
        deterministic=True,
        force_row_wise=True,
        n_jobs=1,
        verbosity=-1,
    )


def fit_models(X: np.ndarray, y: np.ndarray) -> FittedModels:
    ebm = _ebm()
    started = time.perf_counter()
    ebm.fit(X, y)
    ebm_seconds = time.perf_counter() - started
    if getattr(ebm, "link_", "identity") != "identity":
        raise RuntimeError(
            f"EBM link is {ebm.link_!r}; the chip sum requires an identity link."
        )
    if len(ebm.term_features_) != X.shape[1] or any(len(term) != 1 for term in ebm.term_features_):
        raise RuntimeError("EBM fit produced interaction terms; interactions must stay off.")
    lightgbm = _lightgbm()
    started = time.perf_counter()
    lightgbm.fit(X, y)
    lightgbm_seconds = time.perf_counter() - started
    return FittedModels(
        ebm=ebm,
        lightgbm=lightgbm,
        ebm_seconds=ebm_seconds,
        lightgbm_seconds=lightgbm_seconds,
    )


def ebm_term_matrix(ebm: ExplainableBoostingRegressor, X: np.ndarray) -> np.ndarray:
    """Native main-effect shapes, before the paid term is re-zeroed. Columns follow FEATURE_NAMES."""
    raw = np.asarray(ebm.eval_terms(X), dtype=np.float64)
    if raw.ndim == 1:
        raw = raw.reshape(1, -1)
    columns = np.empty((len(X), len(FEATURE_NAMES)), dtype=np.float64)
    for term_index, features in enumerate(ebm.term_features_):
        columns[:, int(features[0])] = raw[:, term_index]
    return columns


def intercept_value(ebm: ExplainableBoostingRegressor) -> float:
    return float(np.reshape(np.asarray(ebm.intercept_, dtype=np.float64), -1)[0])


def f_boost_at_zero(ebm: ExplainableBoostingRegressor, X: np.ndarray) -> float:
    """Shape value of paid_boost at tier 0. Constant for a main-effect model."""
    probe = np.array(X[:1], dtype=np.float64, copy=True)
    probe[0, FEATURE_NAMES.index("paid_boost")] = 0.0
    value = float(ebm_term_matrix(ebm, probe)[0, FEATURE_NAMES.index("paid_boost")])
    paid_index = FEATURE_NAMES.index("paid_boost")
    observed = np.asarray(X[:, paid_index], dtype=np.float64)
    zeros = np.flatnonzero(observed == 0.0)
    if zeros.size:
        at_rows = ebm_term_matrix(ebm, X[zeros])[:, paid_index]
        if float(np.max(np.abs(at_rows - value))) > IDENTITY_TOLERANCE:
            raise RuntimeError("f_boost(0) is not a single value; the paid shape is not a main effect.")
    return value


def center_boost_shape(
    terms: np.ndarray,
    intercept: float,
    f_boost_0: float,
) -> dict[str, np.ndarray]:
    """Center the boost shape so f_boost(0) = 0, and move that constant into the intercept.

    points_paid_boost = f_boost(tier) - f_boost(0)
    baseline = intercept + f_boost(0)
    The four point columns plus baseline then sum to the native prediction.
    """
    terms = np.asarray(terms, dtype=np.float64)
    paid = terms[:, FEATURE_NAMES.index("paid_boost")] - float(f_boost_0)
    baseline = float(intercept) + float(f_boost_0)
    return {
        "points_rent": terms[:, FEATURE_NAMES.index("rent")].copy(),
        "points_commute": terms[:, FEATURE_NAMES.index("commute_min")].copy(),
        "points_size": terms[:, FEATURE_NAMES.index("size_sqft")].copy(),
        "points_paid_boost": paid,
        "baseline": np.full(len(terms), baseline, dtype=np.float64),
    }


def prediction_from_terms(terms: np.ndarray, intercept: float) -> np.ndarray:
    return np.asarray(terms, dtype=np.float64).sum(axis=1) + float(intercept)


def display_total(chips: dict[str, np.ndarray]) -> np.ndarray:
    return (
        chips["points_rent"]
        + chips["points_commute"]
        + chips["points_size"]
        + chips["points_paid_boost"]
        + chips["baseline"]
    )
