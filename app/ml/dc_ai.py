from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def risk_level_from_prediction(value: float, thresholds: dict[str, float]) -> str:
    if value <= thresholds["low_max"]:
        return "LOW"
    if value <= thresholds["medium_max"]:
        return "MEDIUM"
    if value <= thresholds["high_max"]:
        return "HIGH"
    return "VERY_HIGH"


def _clip_score(v: float) -> float:
    return float(max(0.0, min(100.0, v)))


def _status_from_score(score: float, safe_min: float, warning_min: float) -> str:
    if score >= safe_min:
        return "SAFE"
    if score >= warning_min:
        return "WARNING"
    return "HUMAN_REVIEW"


def evaluate_dc_ai(
    one_row_df: pd.DataFrame,
    prediction_value: float,
    bundle: dict[str, Any],
    dc_ai_cfg: dict[str, Any],
) -> dict[str, Any]:
    stats = bundle["train_stats"]
    feature_cols = bundle["feature_cols"]
    row = one_row_df[feature_cols].copy()

    weights = dc_ai_cfg["score_weights"]

    reasons: list[str] = []

    missing_cnt = int(row.isna().sum().sum())
    total_cells = int(row.shape[1])
    missing_ratio = missing_cnt / max(total_cells, 1)

    range_error = 0
    for c, b in stats["numeric_bounds"].items():
        v = float(row.iloc[0][c])
        if v < b["min"] or v > b["max"]:
            range_error += 1

    data_quality_score = _clip_score(100.0 - missing_ratio * 100.0 - range_error * 15.0)
    if data_quality_score < 75:
        reasons.append("데이터 품질 저하(결측/범위 오류 가능성)")

    cat_counts = stats["categorical_value_counts"]
    min_count = int(dc_ai_cfg["min_training_coverage_count"])
    coverage_hits: list[int] = []
    for c, value_map in cat_counts.items():
        key = str(row.iloc[0][c])
        coverage_hits.append(int(value_map.get(key, 0)))

    combo_df = pd.DataFrame(stats["combo_counts"])
    combo_match = combo_df[
        (combo_df["region"].astype(str) == str(row.iloc[0]["region"]))
        & (combo_df["weekday"].astype(str) == str(row.iloc[0]["weekday"]))
        & (combo_df["road_type"].astype(str) == str(row.iloc[0]["road_type"]))
    ]
    combo_count = int(combo_match["count"].iloc[0]) if not combo_match.empty else 0

    weak_dims = sum(1 for x in coverage_hits if x < min_count)
    coverage_score = _clip_score(100.0 - weak_dims * 20.0 - (20.0 if combo_count < min_count else 0.0))
    if coverage_score < 70:
        reasons.append("학습 데이터 커버리지 부족")

    pre = bundle["regression_model"].named_steps.get("preprocess")
    if pre is not None and hasattr(pre, "transform"):
        enc = pre.transform(row)
    else:
        enc = row.to_numpy()
    if hasattr(enc, "toarray"):
        enc = enc.toarray()

    iso = stats["ood_detector"]
    ood_raw = float(iso.decision_function(enc)[0])
    train_min = stats["ood_score_train"]["min"]
    train_max = stats["ood_score_train"]["max"]
    if train_max - train_min <= 1e-6:
        ood_score = 50.0
    else:
        ood_score = _clip_score((ood_raw - train_min) / (train_max - train_min) * 100.0)

    nn = stats["nn_model"]
    nn_result = nn.kneighbors(enc)
    if isinstance(nn_result, tuple) and len(nn_result) >= 2:
        dist = nn_result[0]
    else:
        dist = nn_result

    first = dist[0][0]
    while isinstance(first, (list, tuple)) and first:
        first = first[0]
    nn_dist = float(first)
    p95 = stats["nn_distance_train"]["p95"]
    if nn_dist > p95:
        ood_score = _clip_score(ood_score - 25.0)

    if ood_score < 70:
        reasons.append("학습 분포 대비 OOD 가능성")

    reg_model = bundle["regression_model"]

    variants = [row.copy()]
    if "hour" in row.columns:
        v = row.copy()
        v.loc[v.index[0], "hour"] = max(0, min(23, float(v.iloc[0]["hour"]) + 1))
        variants.append(v)
    if "month" in row.columns:
        v = row.copy()
        v.loc[v.index[0], "month"] = max(1, min(12, float(v.iloc[0]["month"]) + 1))
        variants.append(v)

    preds = [float(reg_model.predict(v)[0]) for v in variants]
    pred_std = float(np.std(preds))
    pred_mean = float(np.mean(preds)) if preds else 0.0
    rel_var = pred_std / max(abs(pred_mean), 1e-6)
    stability_score = _clip_score(100.0 - rel_var * 200.0)
    if stability_score < 70:
        reasons.append("작은 입력 변화에 대한 예측 민감도 높음")

    clf = bundle["classification_model"]
    high_risk_prob = float(clf.predict_proba(row)[0][1])
    brier = float(bundle["model_report"]["calibration"]["brier_score"])

    # Brier score가 낮을수록 calibration이 좋다.
    calibration_score = _clip_score(100.0 - min(1.0, brier) * 100.0)

    residual_q90 = float(stats["residual_q90"])
    uncertainty_band = {
        "lower": max(0.0, prediction_value - residual_q90),
        "upper": prediction_value + residual_q90,
    }
    if calibration_score < 70:
        reasons.append("예측 확률 calibration 한계")

    dc_ai_score = _clip_score(
        data_quality_score * weights["data_quality"]
        + coverage_score * weights["training_coverage"]
        + ood_score * weights["ood"]
        + stability_score * weights["stability"]
        + calibration_score * weights["calibration"]
    )

    thresholds = dc_ai_cfg["thresholds"]
    status = _status_from_score(
        dc_ai_score,
        float(thresholds["safe_min"]),
        float(thresholds["warning_min"]),
    )

    if status == "HUMAN_REVIEW":
        reasons.append("AI 자동 판단 중단: 인간 검토 필요")

    return {
        "components": {
            "data_quality": round(data_quality_score, 2),
            "training_coverage": round(coverage_score, 2),
            "ood": round(ood_score, 2),
            "stability": round(stability_score, 2),
            "calibration": round(calibration_score, 2),
        },
        "dc_ai_score": round(dc_ai_score, 2),
        "status": status,
        "high_risk_probability": round(high_risk_prob, 4),
        "uncertainty_band": uncertainty_band,
        "reasons": sorted(set(reasons)),
    }

