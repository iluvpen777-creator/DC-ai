from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib

from app.core.config import BASE_DIR


MODEL_BUNDLE_PATHS = [
    BASE_DIR / "models" / "dc_ai_bundle.joblib",
    BASE_DIR / "models" / "guardian_road_bundle.joblib",
]


def _resolve_model_bundle_path() -> Path:
    for path in MODEL_BUNDLE_PATHS:
        if path.exists():
            return path
    raise FileNotFoundError("학습된 모델이 없습니다. 먼저 /api/train 을 실행하세요.")


def save_model_bundle(bundle: dict[str, Any]) -> Path:
    target_path = MODEL_BUNDLE_PATHS[0]
    target_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, target_path)
    return target_path


def load_model_bundle() -> dict[str, Any]:
    return joblib.load(_resolve_model_bundle_path())
