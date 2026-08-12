from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.core.config import BASE_DIR


@dataclass
class DatasetBundle:
    raw_df: pd.DataFrame
    canonical_df: pd.DataFrame
    target_series: pd.Series
    mapping: dict[str, str]
    time_column: str | None


def _resolve_data_path(path_value: str) -> Path:
    path = Path(path_value)
    if not path.is_absolute():
        path = BASE_DIR / path
    return path


def _extract_year_month_datetime(series: pd.Series) -> tuple[pd.Series, pd.Series, pd.Series]:
    raw = series.astype(str)
    year = pd.to_numeric(raw.str.extract(r"(\d{4})", expand=False), errors="coerce")
    month = pd.to_numeric(raw.str.extract(r"(\d{1,2})\s*월", expand=False), errors="coerce")

    dt = pd.to_datetime(series, errors="coerce")
    if hasattr(dt, "dt"):
        year = year.fillna(dt.dt.year)
        month = month.fillna(dt.dt.month)

    if hasattr(dt, "isna") and dt.isna().all() and year.notna().any() and month.notna().any():
        dt = pd.to_datetime(
            {
                "year": year.fillna(1970).astype(int),
                "month": month.fillna(1).astype(int),
                "day": 1,
            },
            errors="coerce",
        )

    return year, month, dt


def load_raw_data(raw_data_path: str) -> pd.DataFrame:
    path = _resolve_data_path(raw_data_path)
    if not path.exists():
        raise FileNotFoundError(
            f"데이터 파일을 찾을 수 없습니다: {path}. data/raw 경로에 공공데이터 CSV/XLSX를 저장하세요."
        )

    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    if path.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    raise ValueError("지원하지 않는 파일 형식입니다. CSV 또는 XLSX를 사용하세요.")


def normalize_taas_records(records: list[dict[str, Any]]) -> pd.DataFrame:
    """수집된 TAAS 레코드를 앱에서 바로 활용할 수 있는 표준 형식으로 변환합니다."""
    if not records:
        return pd.DataFrame(columns=["연도", "월", "요일", "시간", "지역", "도로형태", "사고건수"])

    rows: list[dict[str, Any]] = []
    for record in records:
        year = pd.to_numeric(record.get("acdnt_year"), errors="coerce")
        month = pd.to_numeric(record.get("acdnt_dd_dc"), errors="coerce")
        month_text = str(record.get("acdnt_dd_dc", ""))
        month_match = re.search(r"(\d{1,2})\s*월", month_text)
        month_value = int(month_match.group(1)) if month_match else None
        if pd.isna(month):
            month = month_value

        hour_raw = record.get("occrrnc_time_code")
        hour_value = None
        if isinstance(hour_raw, str):
            hour_match = re.search(r"(\d{1,2})", hour_raw)
            if hour_match:
                hour_value = int(hour_match.group(1))
        elif hour_raw is not None:
            hour_value = int(float(hour_raw))

        row = {
            "연도": int(year) if pd.notna(year) else 2023,
            "월": int(month) if month is not None and pd.notna(month) else 1,
            "요일": "미상",
            "시간": hour_value if hour_value is not None else 12,
            "지역": record.get("city_idt_dc") or record.get("region") or "미상",
            "도로형태": record.get("road_stle_dc") or record.get("road_type") or "미상",
            "사고건수": 1,
        }
        rows.append(row)

    df = pd.DataFrame(rows)
    df = df[["연도", "월", "요일", "시간", "지역", "도로형태", "사고건수"]]
    return df


def save_normalized_taas_data(records: list[dict[str, Any]], output_path: str) -> Path:
    """정규화된 데이터프레임을 CSV로 저장해 앱에서 바로 읽도록 합니다."""
    df = normalize_taas_records(records)
    path = _resolve_data_path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")
    return path


def suggest_column_mapping(columns: list[str]) -> dict[str, str | None]:
    rules = {
        "region": ["시군구", "지역", "구군", "행정구역", "region"],
        "month": ["월", "month"],
        "weekday": ["요일", "weekday", "dayofweek"],
        "hour": ["시간", "hour", "time"],
        "road_type": ["도로형태", "도로", "road"],
        "year": ["연도", "년도", "year"],
        "date": ["일자", "날짜", "date"],
    }

    result: dict[str, str | None] = {k: None for k in rules}
    lower_map = {c.lower(): c for c in columns}

    for key, hints in rules.items():
        for hint in hints:
            for lower_col, raw_col in lower_map.items():
                if hint.lower() in lower_col:
                    result[key] = raw_col
                    break
            if result[key]:
                break
    return result


def resolve_column_mapping(df: pd.DataFrame, config: dict[str, Any]) -> dict[str, str | None]:
    schema = config.get("schema", {})
    mapping = dict(schema.get("column_mapping", {}) or {})
    columns = list(df.columns)

    for key in ["region", "month", "weekday", "hour", "road_type", "year", "date"]:
        current = mapping.get(key)
        if current and current in columns:
            continue

        suggested = suggest_column_mapping(columns).get(key)
        if suggested and suggested in columns:
            mapping[key] = suggested
        elif current:
            mapping[key] = current
        else:
            mapping[key] = None

    return mapping


def profile_data(df: pd.DataFrame, config: dict[str, Any]) -> dict[str, Any]:
    schema = config["schema"]
    mapping = resolve_column_mapping(df, config)
    target_column = schema.get("target_column")
    time_column = schema.get("time_column")

    profile: dict[str, Any] = {
        "row_count": int(len(df)),
        "column_count": int(df.shape[1]),
        "columns": list(df.columns),
        "dtypes": {k: str(v) for k, v in df.dtypes.to_dict().items()},
        "missing": df.isna().sum().astype(int).to_dict(),
        "duplicate_rows": int(df.duplicated().sum()),
        "numeric_summary": df.describe(include=[np.number]).to_dict(),
        "source": config["data"].get("source", {}),
        "unit_note": config["data"].get("unit_note"),
        "suggested_mapping": suggest_column_mapping(list(df.columns)),
        "configured_mapping": schema.get("column_mapping", {}),
        "resolved_mapping": mapping,
        "configured_target": target_column,
        "configured_time_column": time_column,
    }

    # 데이터 구조가 예상과 달라도 UI가 최소한의 옵션을 보여줄 수 있도록 기본값을 보강합니다.
    if not profile.get("suggested_mapping"):
        profile["suggested_mapping"] = {}

    outlier_counts: dict[str, int] = {}
    for col in df.select_dtypes(include=[np.number]).columns:
        series = df[col].dropna()
        if len(series) < 5:
            outlier_counts[col] = 0
            continue
        q1 = series.quantile(0.25)
        q3 = series.quantile(0.75)
        iqr = q3 - q1
        if iqr == 0:
            outlier_counts[col] = 0
            continue
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        outlier_counts[col] = int(((series < lower) | (series > upper)).sum())
    profile["outlier_counts_iqr"] = outlier_counts

    period_info: dict[str, Any] = {}
    if time_column and time_column in df.columns:
        year_from_time, _, dt = _extract_year_month_datetime(df[time_column])
        if hasattr(dt, "notna") and dt.notna().any():
            period_info = {
                "time_column": time_column,
                "start": str(dt.min()),
                "end": str(dt.max()),
            }
        elif year_from_time.notna().any():
            period_info = {
                "time_column": time_column,
                "start": int(year_from_time.min()),
                "end": int(year_from_time.max()),
            }
    elif mapping.get("year") and mapping["year"] in df.columns:
        year_series, _, _ = _extract_year_month_datetime(df[mapping["year"]])
        if year_series.notna().any():
            period_info = {
                "time_column": mapping["year"],
                "start": int(year_series.min()),
                "end": int(year_series.max()),
            }
    profile["period"] = period_info

    region_col = mapping.get("region")
    if region_col and region_col in df.columns:
        regions = df[region_col].dropna().astype(str)
        region_options = sorted(regions.unique().tolist())
        profile["region_scope"] = {
            "unique_region_count": int(regions.nunique()),
            "sample_regions": region_options[:25],
            "options": region_options,
        }
    else:
        profile["region_scope"] = {
            "message": "region 매핑이 아직 설정되지 않았습니다.",
            "options": ["서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종"],
        }

    road_col = mapping.get("road_type")
    if road_col and road_col in df.columns:
        roads = df[road_col].dropna().astype(str)
        top_road_types = roads.value_counts().head(30).index.tolist()
        profile["road_type_scope"] = {
            "unique_road_type_count": int(roads.nunique()),
            "top_road_types": top_road_types,
        }
    else:
        profile["road_type_scope"] = {
            "message": "road_type 매핑이 아직 설정되지 않았습니다.",
            "top_road_types": ["교차로", "단일로", "고속도로", "이면도로"],
        }

    weekday_col = mapping.get("weekday")
    if weekday_col and weekday_col in df.columns:
        weekdays = sorted(df[weekday_col].dropna().astype(str).unique().tolist())
        profile["weekday_scope"] = {
            "unique_weekday_count": int(len(weekdays)),
            "options": weekdays,
        }
    else:
        profile["weekday_scope"] = {
            "unique_weekday_count": 1,
            "options": ["월", "화", "수", "목", "금", "토", "일"],
            "message": "weekday 매핑이 없어 기본값(요일)을 사용합니다.",
        }

    month_candidates = pd.Series(dtype="float64")
    year_candidates = pd.Series(dtype="float64")

    month_col = mapping.get("month")
    if month_col and month_col in df.columns:
        month_raw = pd.to_numeric(df[month_col], errors="coerce")
        if month_raw.notna().any():
            valid_months = month_raw.dropna()
            if ((valid_months >= 1) & (valid_months <= 12)).any():
                month_candidates = month_raw
            else:
                _, parsed_month, _ = _extract_year_month_datetime(df[month_col])
                month_candidates = parsed_month
        else:
            _, parsed_month, _ = _extract_year_month_datetime(df[month_col])
            month_candidates = parsed_month

        if month_candidates.empty:
            parsed_year, parsed_month, _ = _extract_year_month_datetime(df[month_col])
            month_candidates = parsed_month
            year_candidates = parsed_year

    year_col = mapping.get("year")
    if year_col and year_col in df.columns:
        year_raw = pd.to_numeric(df[year_col], errors="coerce")
        if year_raw.notna().any():
            year_candidates = year_raw if year_candidates.empty else year_candidates.fillna(year_raw)
        else:
            parsed_year, _, _ = _extract_year_month_datetime(df[year_col])
            year_candidates = parsed_year if year_candidates.empty else year_candidates.fillna(parsed_year)

    if month_candidates.empty and time_column and time_column in df.columns:
        _, parsed_month, _ = _extract_year_month_datetime(df[time_column])
        month_candidates = parsed_month
    if year_candidates.empty and time_column and time_column in df.columns:
        parsed_year, _, _ = _extract_year_month_datetime(df[time_column])
        year_candidates = parsed_year

    month_options = sorted(
        {
            int(v)
            for v in month_candidates.dropna().tolist()
            if 1 <= int(v) <= 12
        }
    )
    year_options = sorted({int(v) for v in year_candidates.dropna().tolist()})
    profile["time_scope"] = {
        "months": month_options,
        "years": year_options,
    }

    return profile


def validate_schema(df: pd.DataFrame, config: dict[str, Any]) -> tuple[bool, list[str]]:
    errors: list[str] = []
    schema = config["schema"]
    mapping = resolve_column_mapping(df, config)
    target = schema.get("target_column")
    if not target or target not in df.columns:
        for fallback in ["사고건수", "경상자수", "중상자수", "사망자수", "부상신고자수"]:
            if fallback in df.columns:
                target = fallback
                break

    required = ["region", "road_type"]
    for key in required:
        col = mapping.get(key)
        if not col:
            errors.append(f"column_mapping.{key} 가 비어 있습니다.")
            continue
        if col not in df.columns:
            errors.append(f"column_mapping.{key}={col} 컬럼이 실제 데이터에 없습니다.")

    month_col = mapping.get("month")
    month_ok = bool(month_col and month_col in df.columns)
    if not month_ok:
        time_col = schema.get("time_column")
        if time_col and time_col in df.columns:
            _, month_series, _ = _extract_year_month_datetime(df[time_col])
            month_ok = month_series.notna().any()
    if not month_ok:
        errors.append("month 컬럼이 없고 time_column에서 월 정보를 추출할 수 없습니다.")

    if not target:
        errors.append("schema.target_column 이 비어 있습니다.")
    elif target not in df.columns:
        errors.append(f"target_column={target} 컬럼이 실제 데이터에 없습니다.")

    return (len(errors) == 0, errors)


def build_dataset_bundle(df: pd.DataFrame, config: dict[str, Any]) -> DatasetBundle:
    schema = config["schema"]
    mapping = resolve_column_mapping(df, config)
    target_col = schema.get("target_column")
    if not target_col or target_col not in df.columns:
        for fallback in ["사고건수", "경상자수", "중상자수", "사망자수", "부상신고자수"]:
            if fallback in df.columns:
                target_col = fallback
                break
    time_column = schema.get("time_column")

    canonical = pd.DataFrame({
        "region": df[mapping["region"]].astype(str),
        "road_type": df[mapping["road_type"]].astype(str),
    })

    month_series = pd.Series(np.nan, index=df.index, dtype="float64")
    if mapping.get("month") and mapping["month"] in df.columns:
        month_src = df[mapping["month"]]
        month_series = pd.to_numeric(month_src, errors="coerce")
        if month_series.notna().sum() == 0:
            _, parsed_month, _ = _extract_year_month_datetime(month_src)
            month_series = parsed_month
    elif time_column and time_column in df.columns:
        _, parsed_month, _ = _extract_year_month_datetime(df[time_column])
        month_series = parsed_month
    canonical["month"] = month_series

    if mapping.get("weekday") and mapping["weekday"] in df.columns:
        canonical["weekday"] = df[mapping["weekday"]].astype(str)
    else:
        canonical["weekday"] = "미상"

    if mapping.get("hour") and mapping["hour"] in df.columns:
        canonical["hour"] = pd.to_numeric(df[mapping["hour"]], errors="coerce")
    else:
        canonical["hour"] = 12.0

    year_series = pd.Series(np.nan, index=df.index, dtype="float64")
    if mapping.get("year") and mapping["year"] in df.columns:
        year_src = df[mapping["year"]]
        year_series = pd.to_numeric(year_src, errors="coerce")
        if year_series.notna().sum() == 0:
            parsed_year, _, _ = _extract_year_month_datetime(year_src)
            year_series = parsed_year
    elif time_column and time_column in df.columns:
        parsed_year, _, _ = _extract_year_month_datetime(df[time_column])
        year_series = parsed_year
    if year_series.notna().any():
        canonical["year"] = year_series

    if mapping.get("date") and mapping["date"] in df.columns:
        canonical["date"] = pd.to_datetime(df[mapping["date"]], errors="coerce")
    elif time_column and time_column in df.columns:
        _, _, parsed_date = _extract_year_month_datetime(df[time_column])
        if hasattr(parsed_date, "notna") and parsed_date.notna().any():
            canonical["date"] = parsed_date

    target = pd.to_numeric(df[target_col], errors="coerce")

    merged = canonical.copy()
    merged["target"] = target
    merged = merged.dropna(subset=["month", "hour", "target"]).reset_index(drop=True)

    canonical_df = merged.drop(columns=["target"])
    target_series = merged["target"]

    return DatasetBundle(
        raw_df=df,
        canonical_df=canonical_df,
        target_series=target_series,
        mapping={k: v for k, v in mapping.items() if v},
        time_column=time_column,
    )
