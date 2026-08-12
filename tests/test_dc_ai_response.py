from __future__ import annotations

from typing import Any

import pandas as pd

from app.ml.dc_ai import evaluate_dc_ai


def test_evaluate_dc_ai_returns_dc_ai_shape() -> None:
    one_row_df = pd.DataFrame(
        [{"region": "서울", "month": 1, "weekday": "월", "road_type": "교차로", "hour": 7}]
    )

    bundle: dict[str, Any] = {
        "train_stats": {
            "numeric_bounds": {},
            "categorical_value_counts": {},
            "combo_counts": pd.DataFrame(
                [{"region": "서울", "weekday": "월", "road_type": "교차로", "count": 5}]
            ),
            "ood_detector": type("DummyOOD", (), {"decision_function": lambda self, x: [0.0]})(),
            "ood_score_train": {"min": 0.0, "max": 1.0},
            "nn_model": type("DummyNN", (), {"kneighbors": lambda self, x: [[(0.0,)]],})(),
            "nn_distance_train": {"p95": 1.0},
            "residual_q90": 0.5,
        },
        "feature_cols": ["region", "month", "weekday", "road_type", "hour"],
        "regression_model": type(
            "DummyRegressor",
            (),
            {"predict": lambda self, x: [1.0], "named_steps": {"preprocess": type("DummyPre", (), {})()}},
        )(),
        "classification_model": type(
            "DummyClassifier",
            (),
            {"predict_proba": lambda self, x: [[0.2, 0.8]]},
        )(),
        "model_report": {"calibration": {"brier_score": 0.1}},
    }

    dc_cfg = {
        "score_weights": {
            "data_quality": 0.2,
            "training_coverage": 0.2,
            "ood": 0.2,
            "stability": 0.2,
            "calibration": 0.2,
        },
        "min_training_coverage_count": 1,
        "thresholds": {"safe_min": 70.0, "warning_min": 50.0},
    }

    result = evaluate_dc_ai(one_row_df, 1.0, bundle, dc_cfg)

    assert "dc_ai_score" in result
    assert result["status"] in {"SAFE", "WARNING", "HUMAN_REVIEW"}
    assert isinstance(result["components"], dict)
    assert isinstance(result["reasons"], list)
