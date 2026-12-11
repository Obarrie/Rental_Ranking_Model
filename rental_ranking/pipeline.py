"""Fit the CSC 581 rental score and print the fidelity checks.

The classified file has rent, size, and location. It does not publish a fit
label or a payment, so both are defined here. The model sees four inputs:
rent, commute minutes, size, and a paid tier assigned for this study. The
printed points are that model's shape values, after the paid shape is
shifted so tier 0 prints as zero.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from rental_ranking.boost import InfeasibleBoost
from rental_ranking.catalog import DatasetUnavailable, ensure_source_csv, load_eligible, sample_catalog
from rental_ranking.checks import (
    chip_fields,
    holdout_ndcg,
    holdout_r2,
    jsonable,
    m1_chip_identity,
    m2_monotonicity,
    m3_boost_removal,
    m4_known_term,
    shap_comparison,
    tree_shap_values,
)
from rental_ranking.constants import (
    EXPECTED_ELIGIBLE,
    FEATURE_NAMES,
    PAID_BOOST_SOURCE,
    SEED,
    SOUTH_STATION_LAT,
    SOUTH_STATION_LON,
    SOUTH_STATION_NAME,
)
from rental_ranking.modeling import (
    feature_matrix,
    fit_models,
    holdout_split,
    intercept_value,
    prediction_from_terms,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _gate(passed: bool) -> str:
    return "PASS" if passed else "FAIL"


def _iteration(model) -> list[int] | None:
    value = getattr(model, "best_iteration_", None)
    if value is None:
        return None
    return [int(item) for item in np.asarray(value).reshape(-1)]


def _beds(value: float) -> int | float | None:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    number = float(value)
    if not math.isfinite(number):
        return None
    if number.is_integer():
        return int(number)
    return number


def frozen_records(catalog, chips: dict) -> list[dict]:
    # Beds are kept for display and are not a model feature. The point fields
    # are the centered EBM chips, already lined up with this row order.
    frame = catalog.reset_index(drop=True)
    records = []
    for i in range(len(frame)):
        row = frame.iloc[i]
        records.append(
            {
                "listing_id": int(row["listing_id"]),
                "rent": float(row["rent"]),
                "commute_min": float(row["commute_min"]),
                "size_sqft": float(row["size_sqft"]),
                "beds": _beds(row["beds"]),
                "latitude": float(row["latitude"]),
                "longitude": float(row["longitude"]),
                "paid_boost": int(row["paid_boost"]),
                "paid_boost_source": PAID_BOOST_SOURCE,
                "injected_points": float(row["injected_points"]),
                "points_rent": float(chips["points_rent"][i]),
                "points_commute": float(chips["points_commute"][i]),
                "points_size": float(chips["points_size"][i]),
                "points_paid_boost": float(chips["points_paid_boost"][i]),
                "baseline": float(chips["baseline"][i]),
                "fit_score": float(chips["fit_score"][i]),
                "base_fit_score": float(chips["base_fit_score"][i]),
            }
        )
    records.sort(key=lambda record: record["listing_id"])
    return records


def _stored_arrays(records: list[dict], order: np.ndarray) -> dict[str, np.ndarray]:
    """Put the written file back into catalog order.

    The JSON is sorted by listing id. M1 compares those stored numbers with
    the model, row by row, so they have to line up with the feature matrix.
    """
    by_id = {record["listing_id"]: record for record in records}
    names = [
        "points_rent",
        "points_commute",
        "points_size",
        "points_paid_boost",
        "baseline",
        "fit_score",
        "base_fit_score",
    ]
    stored = {name: np.empty(len(order), dtype=np.float64) for name in names}
    for i, listing_id in enumerate(order):
        record = by_id[int(listing_id)]
        for name in names:
            stored[name][i] = float(record[name])
    return stored


def run(raw_dir: Path | None = None, output_dir: Path | None = None) -> dict:
    raw_dir = raw_dir or (REPO_ROOT / "data" / "raw")
    output_dir = output_dir or (REPO_ROOT / "outputs")
    output_dir.mkdir(parents=True, exist_ok=True)

    # The UCI 100K table is semicolon-delimited. If that download fails, the
    # run stops. Rows are not invented to fill the catalog.
    csv_path = ensure_source_csv(raw_dir)
    print("Loading the 100K file and freezing the Boston catalog.", flush=True)
    # Boston filter: city Boston, state MA, and a present coordinate pair,
    # rent (the file's price), and square feet. Anything the file marks as
    # featured, sponsored, or promoted is not read.
    eligible = load_eligible(csv_path)
    if len(eligible) != EXPECTED_ELIGIBLE:
        raise DatasetUnavailable(
            f"Eligible Boston rows: {len(eligible)}. Expected {EXPECTED_ELIGIBLE}. "
            "Stopping before the fit. No listings were invented."
        )
    # Keep every eligible row. Commute minutes to South Station are computed
    # once from each listing's coordinates and then stored. Later steps do
    # not call a travel service. Latitude and longitude are not model features.
    # Tiers are assigned on that catalog, not copied from the file. Half the
    # rows are unpaid. Each paid boost gets a quarter, with a half rounding
    # up so the two paid tiers match, and the unpaid tier takes the leftover
    # row. Every row is marked study_injected.
    # B is the smallest value above 0 such that every boosted listing ranks
    # strictly above the rank it would have with that listing's tier set to
    # 0. The other listings keep their tiers. Scores are base utility plus
    # B times the tier, highest first, and a tie goes to the smaller listing
    # id. A smaller B would leave at least one boosted listing in the same
    # slot. B is frozen before any model is fit.
    # The label is z(size) - z(rent) - z(commute), plus the injected points
    # for the row's tier: 0, B, or 2B. Each z-score is computed on this
    # catalog, so the column has mean 0 and standard deviation 1.
    catalog = sample_catalog(eligible, seed=SEED)
    B = float(catalog["B"].iloc[0])
    print(f"Eligible Boston rows: {len(eligible)}. Catalog: {len(catalog)}. B: {B:.12g}.", flush=True)
    # The four model columns, in order: rent, commute_min, size_sqft, paid_boost.
    X = feature_matrix(catalog)
    y = catalog["label"].to_numpy(dtype=np.float64)
    # Hold out 30 percent of the listings before fitting, stratified on the
    # paid tier so each tier's share of the holdout matches the catalog.
    # The holdout is there to catch a broken fit. The label is an additive
    # function and the EBM has that same form, so a weak holdout fit means
    # those steps are wrong. It is not evidence about housing quality.
    split = holdout_split(catalog["paid_boost"].to_numpy(), seed=SEED)

    print("Fitting the holdout EBM and LightGBM.", flush=True)
    # Both models get the same four features and the same label.
    # The EBM uses one shape per feature, with interactions off. Rent is
    # monotone decreasing, commute is monotone decreasing, size is left
    # unconstrained, and the paid tier is monotone increasing. The score is
    # those four shape values plus the intercept.
    # LightGBM is the black-box baseline. It uses the same directions:
    # rent -1, commute -1, size 0, paid tier +1. Its score is not printed.
    holdout_models = fit_models(X[split.train_index], y[split.train_index])
    ebm_holdout_pred = np.asarray(
        holdout_models.ebm.predict(X[split.holdout_index]), dtype=np.float64
    ).reshape(-1)
    lgb_holdout_pred = np.asarray(
        holdout_models.lightgbm.predict(X[split.holdout_index]), dtype=np.float64
    ).reshape(-1)
    y_holdout = y[split.holdout_index]
    # R² gate: holdout R² below 0.95 means the fitting steps failed to
    # recover the additive label. The cutoff flags a broken pipeline. It is
    # not a result about housing quality. The EBM number is the gate.
    r2_ebm = holdout_r2(y_holdout, ebm_holdout_pred)
    r2_lgb = holdout_r2(y_holdout, lgb_holdout_pred)

    # The EBM centers each shape, so the paid shape at tier 0 need not be 0.
    # Shift that shape so f_boost(0) = 0, and add the same constant to the
    # intercept. Paid points are then f_boost(tier) - f_boost(0). Rent,
    # commute, and size points stay the EBM shape values. The baseline is
    # the intercept plus f_boost(0). Those five numbers sum to predict(x).
    # This is a rewrite of the fitted function, not a second fit.
    holdout_chips = chip_fields(holdout_models.ebm, X[split.holdout_index])
    # M4, known-term recovery: on the holdout, the mean absolute error
    # between those paid points and the injected points 0, B, or 2B.
    # Pass when that error is at most 0.05 times B. A miss leaves the chip
    # as whatever the model computed. The paid points are not overwritten
    # with the injected table.
    m4 = m4_known_term(
        holdout_chips["points_paid_boost"],
        catalog["injected_points"].to_numpy(dtype=np.float64)[split.holdout_index],
        B,
    )
    # TreeSHAP splits each LightGBM prediction into one number per feature.
    # Those numbers are compared with the EBM's own shape values on the
    # same holdout rows, before the paid shape is re-zeroed. The report is
    # the mean absolute difference and the sign agreement, per feature.
    # There is no pass line. Disagreement is a comparison of two models.
    shap_values, shap_method, shap_additivity = tree_shap_values(
        holdout_models.lightgbm, X[split.holdout_index]
    )
    shap_table = shap_comparison(holdout_chips["terms"], shap_values)
    ndcg_ebm = holdout_ndcg(y_holdout, ebm_holdout_pred)
    ndcg_lgb = holdout_ndcg(y_holdout, lgb_holdout_pred)

    # Refit on the full catalog only after the EBM R² gate and M4 both pass.
    # The frozen file comes from that refit. M1, M2, and M3 read that file.
    refit = bool(r2_ebm["passed"] and m4["passed"])
    m1 = None
    m2 = None
    m3 = None
    refit_models = None
    frozen_path = None
    if refit:
        print("Holdout checks passed. Refitting on the full catalog.", flush=True)
        refit_models = fit_models(X, y)
        fresh = chip_fields(refit_models.ebm, X)
        records = frozen_records(catalog.reset_index(drop=True), fresh)
        payload = {
            "seed": SEED,
            "B": B,
            "anchor_name": SOUTH_STATION_NAME,
            "anchor_latitude": SOUTH_STATION_LAT,
            "anchor_longitude": SOUTH_STATION_LON,
            "paid_boost_source": PAID_BOOST_SOURCE,
            "listings": records,
        }
        frozen_path = output_dir / "frozen_listings.json"
        payload_text = json.dumps(payload, indent=2) + "\n"
        frozen_path.write_text(payload_text)
        # The Next.js screen reads this copy. Same bytes as the pipeline output.
        screen_path = REPO_ROOT / "data" / "frozen_listings.json"
        screen_path.parent.mkdir(parents=True, exist_ok=True)
        screen_path.write_text(payload_text)
        reloaded = json.loads(frozen_path.read_text())
        stored = _stored_arrays(
            reloaded["listings"],
            catalog["listing_id"].to_numpy(),
        )
        # M1, chip identity. The stored points and baseline match the
        # centered EBM, they sum to the stored fit score, and that score
        # equals predict. The same identity is checked for 20 random weight
        # vectors in [0, 2] on each feature. The numbers are read back from
        # the JSON just written. Pass: 0 mismatches.
        m1 = m1_chip_identity(refit_models.ebm, X, stored)
        m1.pop("chips", None)
        # M2, monotonicity. Holding the other features at each listing's own
        # values, raising rent across the observed rents never raises the
        # prediction. The same probe is run for commute. LightGBM gets both
        # probes. Pass: 0 violations on both models.
        m2 = m2_monotonicity(refit_models.ebm, refit_models.lightgbm, X)
        # M3, boost removal. For every tier above 0, setting that tier to 0
        # strictly lowers the score and strictly worsens the listing's rank
        # in the full catalog. Ties still break by listing id. The paid chip
        # equals that score drop. Pass: every boosted row.
        m3 = m3_boost_removal(
            fresh["fit_score"],
            fresh["base_fit_score"],
            fresh["points_paid_boost"],
            catalog["paid_boost"].to_numpy(),
            catalog["listing_id"].to_numpy(),
        )

    import interpret
    import lightgbm
    import shap
    import sklearn

    metrics = {
        "seed": SEED,
        "eligible_rows": int(len(eligible)),
        "catalog_rows": int(len(catalog)),
        "tier_counts": {
            str(tier): int(np.sum(catalog["paid_boost"].to_numpy() == tier))
            for tier in (0, 1, 2)
        },
        "B": B,
        "holdout_rows": int(len(split.holdout_index)),
        "holdout_r2_ebm": r2_ebm,
        "holdout_r2_lightgbm": r2_lgb,
        "M4": m4,
        "refit": refit,
        "M1": m1,
        "M2": m2,
        "M3": m3,
        "shap_method": shap_method,
        "shap_additivity_max_abs_error": shap_additivity,
        "shap_vs_ebm": shap_table,
        "holdout_ndcg_ebm": ndcg_ebm,
        "holdout_ndcg_lightgbm": ndcg_lgb,
        "ndcg_note": "relevance = label - min(label) on the holdout, because sklearn NDCG rejects negative relevance",
        "fit_seconds": {
            "ebm_holdout": holdout_models.ebm_seconds,
            "lightgbm_holdout": holdout_models.lightgbm_seconds,
            "ebm_refit": None if refit_models is None else refit_models.ebm_seconds,
            "lightgbm_refit": None if refit_models is None else refit_models.lightgbm_seconds,
        },
        "ebm_best_iteration_holdout": _iteration(holdout_models.ebm),
        "ebm_best_iteration_refit": None if refit_models is None else _iteration(refit_models.ebm),
        "features": list(FEATURE_NAMES),
        "versions": {
            "numpy": np.__version__,
            "interpret": interpret.__version__,
            "lightgbm": lightgbm.__version__,
            "shap": shap.__version__,
            "sklearn": sklearn.__version__,
        },
    }
    # Before the paid shape is re-zeroed, the four EBM shape values plus the
    # intercept equal predict on the holdout. That check is about the EBM.
    native = prediction_from_terms(holdout_chips["terms"], intercept_value(holdout_models.ebm))
    metrics["ebm_native_additivity_max_abs_error"] = float(
        np.max(np.abs(native - holdout_chips["fit_score"]))
    )
    metrics_path = output_dir / "metrics.json"
    metrics_path.write_text(json.dumps(jsonable(metrics), indent=2) + "\n")
    report = format_report(metrics, frozen_path)
    print(report)
    return metrics


def format_report(metrics: dict, frozen_path: Path | None) -> str:
    # A check that was not run is printed as NOT RUN. A check that ran and
    # missed is printed as FAIL. Neither is reported as a pass.
    r2 = metrics["holdout_r2_ebm"]
    m4 = metrics["M4"]
    lines = [
        f"eligible_rows: {metrics['eligible_rows']}",
        f"catalog_rows: {metrics['catalog_rows']}",
        f"tier_counts: {metrics['tier_counts']}",
        f"B: {metrics['B']:.12g}",
        f"holdout_rows: {metrics['holdout_rows']}",
        f"holdout_r2_ebm: {r2['r2']:.6f}",
        f"holdout_r2_gate_{r2['gate']}: {_gate(r2['passed'])}",
        f"holdout_r2_lightgbm: {metrics['holdout_r2_lightgbm']['r2']:.6f}",
        f"M4_mae: {m4['mae']:.6g}",
        f"M4_tolerance: {m4['tolerance']:.6g}",
        f"M4: {_gate(m4['passed'])}",
        f"refit: {'yes' if metrics['refit'] else 'no'}",
    ]
    if metrics["M1"] is None:
        lines.append("M1_mismatches: not computed (holdout gate failed; model was not refit)")
        lines.append("M1: NOT RUN")
    else:
        lines.append(f"M1_mismatches: {metrics['M1']['mismatches']}")
        lines.append(f"M1_row_mismatches: {metrics['M1']['row_mismatches']}")
        lines.append(f"M1_weight_mismatches: {metrics['M1']['weight_mismatches']}")
        lines.append(
            f"M1_additivity_max_abs_error: {metrics['M1']['additivity_max_abs_error']:.3g}"
        )
        lines.append(f"M1: {_gate(metrics['M1']['passed'])}")
    if metrics["M2"] is None:
        lines.append("M2_violations: not computed (holdout gate failed; model was not refit)")
        lines.append("M2: NOT RUN")
    else:
        m2 = metrics["M2"]
        lines.append(f"M2_violations: {m2['violations']}")
        lines.append(f"M2_ebm_rent: {m2['ebm_rent']['violations']}")
        lines.append(f"M2_ebm_commute: {m2['ebm_commute']['violations']}")
        lines.append(f"M2_lightgbm_rent: {m2['lightgbm_rent']['violations']}")
        lines.append(f"M2_lightgbm_commute: {m2['lightgbm_commute']['violations']}")
        lines.append(f"M2_max_upward_ebm_rent: {m2['ebm_rent']['max_upward']:.3g}")
        lines.append(f"M2_max_upward_ebm_commute: {m2['ebm_commute']['max_upward']:.3g}")
        lines.append(f"M2_max_upward_lightgbm_rent: {m2['lightgbm_rent']['max_upward']:.3g}")
        lines.append(
            f"M2_max_upward_lightgbm_commute: {m2['lightgbm_commute']['max_upward']:.3g}"
        )
        lines.append(f"M2: {_gate(m2['passed'])}")
    if metrics["M3"] is None:
        lines.append("M3_share: not computed (holdout gate failed; model was not refit)")
        lines.append("M3: NOT RUN")
    else:
        m3 = metrics["M3"]
        lines.append(f"M3_share: {m3['share']:.6f}")
        lines.append(f"M3_n_ok: {m3['n_ok']} of {m3['n_boosted']}")
        lines.append(f"M3_score_failures: {m3['score_failures']}")
        lines.append(f"M3_rank_failures: {m3['rank_failures']}")
        lines.append(f"M3_chip_failures: {m3['chip_failures']}")
        lines.append(f"M3_min_score_drop: {m3['min_score_drop']:.6g}")
        lines.append(f"M3: {_gate(m3['passed'])}")
    lines.append(f"shap_method: {metrics['shap_method']}")
    lines.append(
        f"shap_additivity_max_abs_error: {metrics['shap_additivity_max_abs_error']:.3g}"
    )
    for name, row in metrics["shap_vs_ebm"].items():
        lines.append(f"shap_mean_abs_diff_{name}: {row['mean_abs_diff']:.6g}")
        lines.append(f"shap_sign_agreement_{name}: {row['sign_agreement']:.6f}")
    lines.append(
        "ebm_native_additivity_max_abs_error: "
        f"{metrics['ebm_native_additivity_max_abs_error']:.3g}"
    )
    lines.append(f"holdout_ndcg_ebm: {metrics['holdout_ndcg_ebm']:.6f}")
    lines.append(f"holdout_ndcg_lightgbm: {metrics['holdout_ndcg_lightgbm']:.6f}")
    fit = metrics["fit_seconds"]
    lines.append(f"fit_seconds_ebm_holdout: {fit['ebm_holdout']:.3f}")
    lines.append(f"fit_seconds_lightgbm_holdout: {fit['lightgbm_holdout']:.3f}")
    if fit["ebm_refit"] is not None:
        lines.append(f"fit_seconds_ebm_refit: {fit['ebm_refit']:.3f}")
        lines.append(f"fit_seconds_lightgbm_refit: {fit['lightgbm_refit']:.3f}")
    if frozen_path is not None:
        lines.append(f"frozen_listings: {frozen_path}")
    return "\n".join(lines)


def main() -> int:
    # Stop if the 100K file cannot be downloaded, or if no B meets the rank
    # rule. Do not substitute invented listings or a hand-chosen B.
    try:
        run()
    except (DatasetUnavailable, InfeasibleBoost) as exc:
        print(str(exc))
        return 1
    return 0
