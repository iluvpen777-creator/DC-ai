from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    rng = np.random.default_rng(42)
    regions = ["서울", "부산", "대구", "인천", "광주", "대전"]
    weekdays = ["월", "화", "수", "목", "금", "토", "일"]
    roads = ["교차로", "단일로", "고속도로", "이면도로"]

    rows = []
    for year in range(2019, 2025):
        for month in range(1, 13):
            for weekday in weekdays:
                for hour in [7, 9, 12, 18, 21]:
                    for region in regions:
                        road = rng.choice(roads)
                        base = 6 + (month in [10, 11, 12]) * 2 + (weekday in ["금", "토"]) * 1.5
                        rush = 3 if hour in [7, 9, 18] else 1
                        region_factor = regions.index(region) * 0.35
                        road_factor = roads.index(road) * 0.45
                        noise = rng.normal(0, 1.8)
                        accidents = max(0, base + rush + region_factor + road_factor + noise)
                        rows.append(
                            {
                                "연도": year,
                                "월": month,
                                "요일": weekday,
                                "시간": hour,
                                "지역": region,
                                "도로형태": road,
                                "사고건수": round(accidents, 2),
                            }
                        )

    df = pd.DataFrame(rows)
    out_path = Path("data/raw/traffic_accident_data.csv")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False, encoding="utf-8-sig")
    print(f"Demo data created: {out_path} ({len(df)} rows)")


if __name__ == "__main__":
    main()
