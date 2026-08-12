from __future__ import annotations

from typing import Any

import pandas as pd

from app.core.config import load_config
from app.services.data_service import load_raw_data


def _safe_group(df: pd.DataFrame, col: str, target_col: str) -> list[dict[str, Any]]:
    g = (
        df[[col, target_col]]
        .dropna()
        .groupby(col, as_index=False)[target_col]
        .sum()
        .sort_values(col)
    )
    return [{"label": str(r[col]), "value": float(r[target_col])} for _, r in g.iterrows()]


def build_basic_trends() -> dict[str, Any]:
    cfg = load_config()
    df = load_raw_data(cfg["data"]["raw_data_path"])

    schema = cfg["schema"]
    mapping = schema["column_mapping"]
    target = schema["target_column"]

    if not target or target not in df.columns:
        raise ValueError("target_column 설정이 필요합니다.")

    trends: dict[str, Any] = {}

    if mapping.get("year") and mapping["year"] in df.columns:
        trends["yearly"] = _safe_group(df, mapping["year"], target)
    if mapping.get("month") and mapping["month"] in df.columns:
        trends["monthly"] = _safe_group(df, mapping["month"], target)
    if mapping.get("weekday") and mapping["weekday"] in df.columns:
        trends["weekday"] = _safe_group(df, mapping["weekday"], target)
    if mapping.get("hour") and mapping["hour"] in df.columns:
        trends["hourly"] = _safe_group(df, mapping["hour"], target)
    if mapping.get("region") and mapping["region"] in df.columns:
        top_region = (
            df[[mapping["region"], target]]
            .dropna()
            .groupby(mapping["region"], as_index=False)[target]
            .sum()
            .sort_values(target, ascending=False)
            .head(20)
        )
        trends["region_top20"] = [
            {"label": str(r[mapping["region"]]), "value": float(r[target])}
            for _, r in top_region.iterrows()
        ]

    return trends
