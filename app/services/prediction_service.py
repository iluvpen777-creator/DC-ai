from __future__ import annotations

from typing import Any

import pandas as pd

from app.core.config import load_config
from app.ml.dc_ai import evaluate_dc_ai, risk_level_from_prediction
from app.ml.model_registry import load_model_bundle
from app.services.data_service import build_dataset_bundle, load_raw_data


def _build_actual_comparison(values: dict[str, Any], config: dict[str, Any], pred: float) -> dict[str, Any]:
    try:
        raw_df = load_raw_data(config["data"]["raw_data_path"])
        dataset = build_dataset_bundle(raw_df, config)

        hist = dataset.canonical_df.copy().reset_index(drop=True)
        hist["target"] = dataset.target_series.reset_index(drop=True)

        if values.get("region") not in {None, ""}:
            hist = hist[hist["region"].astype(str) == str(values["region"])]
        if values.get("month") not in {None, ""}:
            m = float(values["month"])
            hist = hist[hist["month"].astype(float) == m]
        if values.get("weekday") not in {None, ""} and "weekday" in hist.columns:
            hist = hist[hist["weekday"].astype(str) == str(values["weekday"])]
        if values.get("road_type") not in {None, ""}:
            hist = hist[hist["road_type"].astype(str) == str(values["road_type"])]

        if "year" in hist.columns:
            hist["year"] = hist["year"].astype(float)
            years = sorted({int(y) for y in hist["year"].dropna().unique() if pd.notna(y)})
            target_years = [y for y in years if 2023 <= y <= 2025]
            if target_years:
                hist = hist[hist["year"].isin(target_years)]
            else:
                hist = hist[hist["year"].isin(years)]

        sample_count = int(len(hist))
        if sample_count == 0:
            return {
                "actual_mean": None,
                "actual_sum": None,
                "sample_count": 0,
                "difference_vs_actual_mean": None,
                "message": "조건에 맞는 실제 데이터가 없어 비교할 수 없습니다.",
            }

        actual_mean = float(hist["target"].mean())
        actual_sum = float(hist["target"].sum())
        diff = float(pred - actual_mean)
        return {
            "actual_mean": round(actual_mean, 4),
            "actual_sum": round(actual_sum, 4),
            "sample_count": sample_count,
            "difference_vs_actual_mean": round(diff, 4),
            "message": "2023~2025년 조건에 맞는 실제값 평균과 비교 결과입니다.",
        }
    except Exception as e:
        return {
            "actual_mean": None,
            "actual_sum": None,
            "sample_count": 0,
            "difference_vs_actual_mean": None,
            "message": f"비교 데이터를 계산하지 못했습니다: {e}",
        }


def predict_with_dc_ai(values: dict[str, Any]) -> dict[str, Any]:
    config = load_config()
    bundle = load_model_bundle()

    feature_cols = bundle["feature_cols"]
    row = {k: values.get(k) for k in feature_cols}

    if row.get("weekday") in {None, ""}:
        row["weekday"] = "미상"
    if row.get("hour") in {None, ""}:
        row["hour"] = 12

    required = [k for k in ["region", "month", "road_type"] if k in feature_cols]
    missing = [k for k in required if row.get(k) in {None, ""}]
    if missing:
        raise ValueError(f"필수 입력 누락: {missing}")

    if "month" in row and row.get("month") not in {None, ""}:
        row["month"] = float(row["month"])
    if "hour" in row and row.get("hour") not in {None, ""}:
        row["hour"] = float(row["hour"])
    if "year" in feature_cols:
        year_val = row.get("year")
        row["year"] = float(year_val) if year_val not in {None, ""} else 0.0

    input_df = pd.DataFrame([row])

    pred = float(bundle["regression_model"].predict(input_df)[0])
    risk = risk_level_from_prediction(pred, bundle["risk_thresholds"])

    dc_ai = evaluate_dc_ai(input_df, pred, bundle, config["dc_ai"])
    comparison = _build_actual_comparison(values, config, pred)

    status_message = {
        "SAFE": "AI 예측을 참고할 수 있습니다.",
        "WARNING": "AI 예측에 불확실성이 존재합니다.",
        "HUMAN_REVIEW": "AI 자동 판단을 중단합니다. 인간의 검토가 필요합니다.",
    }[dc_ai["status"]]

    return {
        "prediction": {
            "expected_accidents": round(pred, 4),
            "risk_level": risk,
        },
        "dc_ai": dc_ai,
        "actual_comparison": comparison,
        "status_message": status_message,
        "disclaimer": config["ui"]["disclaimer"],
        "data_source": config["data"]["source"],
    }
