from __future__ import annotations

from pathlib import Path
from typing import Any

from app.core.config import BASE_DIR, load_config
from app.ml.model_registry import save_model_bundle
from app.ml.training import train_all_models
from app.services.data_service import build_dataset_bundle, load_raw_data, profile_data, validate_schema
from app.services.io_utils import read_json, write_json


def run_training(force: bool = False) -> dict[str, Any]:
    config = load_config()
    raw_df = load_raw_data(config["data"]["raw_data_path"])

    valid, errors = validate_schema(raw_df, config)
    if not valid:
        raise ValueError("스키마 매핑 오류: " + " | ".join(errors))

    bundle = build_dataset_bundle(raw_df, config)

    if len(bundle.canonical_df) < 200 and not force:
        raise ValueError(
            "유효 샘플 수가 200 미만입니다. 데이터 품질을 확인하거나 force=true로 재시도하세요."
        )

    trained = train_all_models(bundle.canonical_df, bundle.target_series, config["model"])
    save_model_bundle(trained.bundle)

    report_path = BASE_DIR / config["data"]["model_report_path"]
    write_json(report_path, trained.report)

    profile = profile_data(raw_df, config)
    profile_path = BASE_DIR / config["data"]["profile_report_path"]
    write_json(profile_path, profile)

    return {
        "message": "학습이 완료되었습니다.",
        "model_report": trained.report,
        "profile_report_path": str(profile_path),
        "model_report_path": str(report_path),
    }


def refresh_profile_report(force: bool = False) -> dict[str, Any]:
    config = load_config()
    profile_path = BASE_DIR / config["data"]["profile_report_path"]

    if not force and profile_path.exists():
        try:
            return read_json(profile_path)
        except Exception:
            pass

    raw_df = load_raw_data(config["data"]["raw_data_path"])
    prof = profile_data(raw_df, config)
    write_json(profile_path, prof)
    return prof
