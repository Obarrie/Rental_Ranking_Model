"""M1–M4, holdout R², and the TreeSHAP comparison."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.metrics import mean_absolute_error, ndcg_score, r2_score

from rental_ranking.boost import ranks
from rental_ranking.constants import (
    FEATURE_NAMES,
    IDENTITY_TOLERANCE,
    M4_TOLERANCE_FACTOR,
    MONOTONE_TOLERANCE,
    N_WEIGHT_VECTORS,
    R2_BUG_GATE,
    SEED,
)
from rental_ranking.modeling import (
    center_boost_shape,
    display_total,
    ebm_term_matrix,
    f_boost_at_zero,
    intercept_value,
    prediction_from_terms,
)


def monotonicity_violations(
    predict,
    X: np.ndarray,
    feature_index: int,
    grid: np.ndarray,
    tolerance: float = MONOTONE_TOLERANCE,
) -> dict[str, float | int]:
    """Raise one feature along the observed grid. Other columns stay at each row's own values.

    Rent and commute are decreasing constraints, so a higher grid value must not
    raise the prediction.
    """
    grid = np.asarray(grid, dtype=np.float64)
    n_rows = len(X)
    n_grid = len(grid)
    probed = np.repeat(X, n_grid, axis=0)
    probed[:, feature_index] = np.tile(grid, n_rows)
    predicted = np.asarray(predict(probed), dtype=np.float64).reshape(n_rows, n_grid)
    # predicted[:, k+1] is the higher feature value.
    upward = np.diff(predicted, axis=1)
    violations = int(np.count_nonzero(upward > tolerance))
    max_upward = float(upward.max()) if upward.size else 0.0
    return {"violations": violations, "max_upward": max_upward}


def m2_monotonicity(ebm, lightgbm, X: np.ndarray) -> dict[str, Any]:
    rent_index = FEATURE_NAMES.index("rent")
    commute_index = FEATURE_NAMES.index("commute_min")
    rent_grid = np.unique(X[:, rent_index])
    commute_grid = np.unique(X[:, commute_index])
    ebm_rent = monotonicity_violations(ebm.predict, X, rent_index, rent_grid)
    ebm_commute = monotonicity_violations(ebm.predict, X, commute_index, commute_grid)
    lgb_rent = monotonicity_violations(lightgbm.predict, X, rent_index, rent_grid)
    lgb_commute = monotonicity_violations(lightgbm.predict, X, commute_index, commute_grid)
    total = (
        int(ebm_rent["violations"])
        + int(ebm_commute["violations"])
        + int(lgb_rent["violations"])
        + int(lgb_commute["violations"])
    )
    return {
        "violations": total,
        "tolerance": MONOTONE_TOLERANCE,
        "ebm_rent": ebm_rent,
        "ebm_commute": ebm_commute,
        "lightgbm_rent": lgb_rent,
        "lightgbm_commute": lgb_commute,
        "passed": total == 0,
    }


def chip_fields(ebm, X: np.ndarray) -> dict[str, np.ndarray]:
    terms = ebm_term_matrix(ebm, X)
    chips = center_boost_shape(terms, intercept_value(ebm), f_boost_at_zero(ebm, X))
    chips["terms"] = terms
    chips["fit_score"] = np.asarray(ebm.predict(X), dtype=np.float64).reshape(-1)
    zeroed = np.array(X, dtype=np.float64, copy=True)
    zeroed[:, FEATURE_NAMES.index("paid_boost")] = 0.0
    chips["base_fit_score"] = np.asarray(ebm.predict(zeroed), dtype=np.float64).reshape(-1)
    return chips


def m1_chip_identity(ebm, X: np.ndarray, stored: dict[str, np.ndarray] | None = None) -> dict[str, Any]:
    """Stored chips match the centered EBM and sum to predict. Twenty weight vectors too."""
    fresh = chip_fields(ebm, X)
    if stored is None:
        stored = fresh
    n_rows = len(X)
    row_mismatch = np.zeros(n_rows, dtype=bool)
    for name in (
        "points_rent",
        "points_commute",
        "points_size",
        "points_paid_boost",
        "baseline",
        "fit_score",
        "base_fit_score",
    ):
        row_mismatch |= np.abs(np.asarray(stored[name], dtype=np.float64) - fresh[name]) > IDENTITY_TOLERANCE
    stored_total = display_total(stored)
    row_mismatch |= np.abs(stored_total - np.asarray(stored["fit_score"], dtype=np.float64)) > IDENTITY_TOLERANCE
    row_mismatch |= np.abs(np.asarray(stored["fit_score"], dtype=np.float64) - fresh["fit_score"]) > IDENTITY_TOLERANCE
    native = prediction_from_terms(fresh["terms"], intercept_value(ebm))
    additivity_error = float(np.max(np.abs(native - fresh["fit_score"])))
    row_mismatch |= additivity_error > IDENTITY_TOLERANCE

    weight_rng = np.random.default_rng(SEED)
    weights = weight_rng.uniform(0.0, 2.0, size=(N_WEIGHT_VECTORS, 4))
    weight_mismatches = 0
    stored_points = np.column_stack(
        [
            np.asarray(stored["points_rent"], dtype=np.float64),
            np.asarray(stored["points_commute"], dtype=np.float64),
            np.asarray(stored["points_size"], dtype=np.float64),
            np.asarray(stored["points_paid_boost"], dtype=np.float64),
        ]
    )
    fresh_points = np.column_stack(
        [
            fresh["points_rent"],
            fresh["points_commute"],
            fresh["points_size"],
            fresh["points_paid_boost"],
        ]
    )
    stored_baseline = np.asarray(stored["baseline"], dtype=np.float64)
    for weight in weights:
        shown_stored = stored_baseline + stored_points @ weight
        shown_fresh = fresh["baseline"] + fresh_points @ weight
        weight_mismatches += int(np.count_nonzero(np.abs(shown_stored - shown_fresh) > IDENTITY_TOLERANCE))
        if abs(float(weight.sum()) - 4.0) < 1e-12:
            weight_mismatches += int(
                np.count_nonzero(np.abs(shown_stored - fresh["fit_score"]) > IDENTITY_TOLERANCE)
            )
    # Default weights are the chip sum, already counted as row mismatches.
    ones = np.ones(4, dtype=np.float64)
    default_shown = stored_baseline + stored_points @ ones
    row_mismatch |= np.abs(default_shown - fresh["fit_score"]) > IDENTITY_TOLERANCE

    row_count = int(np.count_nonzero(row_mismatch))
    mismatches = row_count + weight_mismatches
    return {
        "mismatches": mismatches,
        "row_mismatches": row_count,
        "weight_mismatches": weight_mismatches,
        "weight_vectors": N_WEIGHT_VECTORS,
        "additivity_max_abs_error": additivity_error,
        "passed": mismatches == 0 and additivity_error <= IDENTITY_TOLERANCE,
        "chips": fresh,
    }


def m3_boost_removal(
    fit_score: np.ndarray,
    base_fit_score: np.ndarray,
    points_paid: np.ndarray,
    paid_boost: np.ndarray,
    listing_ids: np.ndarray,
) -> dict[str, Any]:
    """Share of boosted rows whose score and rank drop by the paid chip."""
    fit_score = np.asarray(fit_score, dtype=np.float64)
    base_fit_score = np.asarray(base_fit_score, dtype=np.float64)
    points_paid = np.asarray(points_paid, dtype=np.float64)
    paid_boost = np.asarray(paid_boost)
    listing_ids = np.asarray(listing_ids)
    original_rank = ranks(fit_score, listing_ids)
    boosted = np.flatnonzero(np.asarray(paid_boost, dtype=np.float64) > 0.0)
    score_fail = 0
    rank_fail = 0
    chip_fail = 0
    ok = 0
    drops: list[float] = []
    for i in boosted:
        replaced = fit_score.copy()
        replaced[i] = base_fit_score[i]
        new_rank = int(ranks(replaced, listing_ids)[i])
        drop = float(fit_score[i] - base_fit_score[i])
        drops.append(drop)
        score_ok = drop > IDENTITY_TOLERANCE
        rank_ok = new_rank > int(original_rank[i])
        chip_ok = abs(float(points_paid[i]) - drop) <= 1e-6
        score_fail += int(not score_ok)
        rank_fail += int(not rank_ok)
        chip_fail += int(not chip_ok)
        ok += int(score_ok and rank_ok and chip_ok)
    n_boosted = int(boosted.size)
    share = float(ok / n_boosted) if n_boosted else float("nan")
    return {
        "share": share,
        "n_boosted": n_boosted,
        "n_ok": ok,
        "score_failures": score_fail,
        "rank_failures": rank_fail,
        "chip_failures": chip_fail,
        "min_score_drop": float(np.min(drops)) if drops else None,
        "passed": n_boosted > 0 and ok == n_boosted,
    }


def m4_known_term(
    points_paid: np.ndarray,
    injected_points: np.ndarray,
    B: float,
) -> dict[str, Any]:
    mae = float(mean_absolute_error(injected_points, points_paid))
    tolerance = float(M4_TOLERANCE_FACTOR * B)
    return {
        "mae": mae,
        "tolerance": tolerance,
        "B": float(B),
        "passed": mae <= tolerance,
    }


def holdout_r2(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, Any]:
    score = float(r2_score(y_true, y_pred))
    return {"r2": score, "gate": R2_BUG_GATE, "passed": score >= R2_BUG_GATE}


def holdout_ndcg(y_true: np.ndarray, y_score: np.ndarray) -> float:
    """NDCG of one ranked list. sklearn rejects negative relevance, so the label is shifted to a minimum of 0."""
    relevance = np.asarray(y_true, dtype=np.float64)
    relevance = relevance - float(np.min(relevance))
    scores = np.asarray(y_score, dtype=np.float64)
    return float(ndcg_score(relevance.reshape(1, -1), scores.reshape(1, -1)))


def tree_shap_values(model, X: np.ndarray) -> tuple[np.ndarray, str, float]:
    """TreeSHAP attributions for the LightGBM model. Returns values, method name, additivity error."""
    X = np.asarray(X, dtype=np.float64)
    method = "shap.TreeExplainer"
    values: np.ndarray | None = None
    try:
        import shap

        explainer = shap.TreeExplainer(model)
        raw = explainer.shap_values(X)
        if hasattr(raw, "values"):
            values = np.asarray(raw.values, dtype=np.float64)
        else:
            values = np.asarray(raw, dtype=np.float64)
        values = np.squeeze(values)
        if values.ndim != 2 or values.shape[1] != X.shape[1]:
            values = None
    except Exception:
        values = None
    pred = np.asarray(model.predict(X), dtype=np.float64).reshape(-1)
    if values is None:
        method = "lightgbm.predict(pred_contrib=True)"
        contrib = np.asarray(model.predict(X, pred_contrib=True), dtype=np.float64)
        values = contrib[:, :-1]
        bias = contrib[:, -1]
        additivity = float(np.max(np.abs(values.sum(axis=1) + bias - pred)))
        return values, method, additivity
    # TreeExplainer's expected value plus attributions should rebuild the prediction.
    try:
        import shap

        explainer = shap.TreeExplainer(model)
        expected = np.asarray(explainer.expected_value, dtype=np.float64).reshape(-1)[0]
        additivity = float(np.max(np.abs(values.sum(axis=1) + expected - pred)))
    except Exception:
        additivity = float("nan")
    if not np.isfinite(additivity) or additivity > 1e-4:
        contrib = np.asarray(model.predict(X, pred_contrib=True), dtype=np.float64)
        values = contrib[:, :-1]
        bias = contrib[:, -1]
        additivity = float(np.max(np.abs(values.sum(axis=1) + bias - pred)))
        method = "lightgbm.predict(pred_contrib=True)"
    return values, method, additivity


def shap_comparison(ebm_terms: np.ndarray, shap_values: np.ndarray) -> dict[str, Any]:
    """Per-feature mean absolute difference and sign agreement. No pass line."""
    ebm_terms = np.asarray(ebm_terms, dtype=np.float64)
    shap_values = np.asarray(shap_values, dtype=np.float64)
    report: dict[str, Any] = {}
    for index, name in enumerate(FEATURE_NAMES):
        left = ebm_terms[:, index]
        right = shap_values[:, index]
        sign_left = np.sign(left)
        sign_right = np.sign(right)
        sign_left[np.abs(left) <= IDENTITY_TOLERANCE] = 0.0
        sign_right[np.abs(right) <= IDENTITY_TOLERANCE] = 0.0
        report[name] = {
            "mean_abs_diff": float(np.mean(np.abs(left - right))),
            "sign_agreement": float(np.mean(sign_left == sign_right)),
        }
    return report


def jsonable(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(item) for item in value]
    if isinstance(value, np.ndarray):
        return jsonable(value.tolist())
    if isinstance(value, (np.floating,)):
        return float(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.bool_,)):
        return bool(value)
    return value
