from __future__ import annotations

import pandas as pd

from app.services import prediction_service


class DummyDataset:
    def __init__(self, canonical_df: pd.DataFrame, target_series: pd.Series) -> None:
        self.canonical_df = canonical_df
        self.target_series = target_series


def test_build_actual_comparison_uses_2023_to_2025_yearly_average(monkeypatch) -> None:
    canonical_df = pd.DataFrame(
        [
            {"region": "서울", "month": 1, "weekday": "월", "road_type": "교차로", "year": 2022},
            {"region": "서울", "month": 1, "weekday": "월", "road_type": "교차로", "year": 2023},
            {"region": "서울", "month": 1, "weekday": "월", "road_type": "교차로", "year": 2024},
            {"region": "서울", "month": 1, "weekday": "월", "road_type": "교차로", "year": 2025},
        ]
    )
    target_series = pd.Series([100.0, 10.0, 20.0, 30.0])

    monkeypatch.setattr(prediction_service, "load_raw_data", lambda path: {"ok": True})
    monkeypatch.setattr(
        prediction_service,
        "build_dataset_bundle",
        lambda raw_df, config: DummyDataset(canonical_df, target_series),
    )

    result = prediction_service._build_actual_comparison(
        {"region": "서울", "month": 1, "weekday": "월", "road_type": "교차로"},
        {"data": {"raw_data_path": "dummy"}},
        25.0,
    )

    assert result["actual_mean"] == 20.0
    assert result["sample_count"] == 3
    assert result["message"].startswith("2023")
