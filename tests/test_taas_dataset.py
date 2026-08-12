import pandas as pd

from app.services.data_service import normalize_taas_records


def test_normalize_taas_records_creates_app_ready_columns() -> None:
    records = [
        {
            "acdnt_year": "2023",
            "acdnt_dd_dc": "2023년 1월",
            "occrrnc_time_code": "07",
            "city_idt_dc": "서울",
            "road_stle_dc": "교차로",
        }
    ]

    df = normalize_taas_records(records)

    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == ["연도", "월", "요일", "시간", "지역", "도로형태", "사고건수"]
    assert df.loc[0, "연도"] == 2023
    assert df.loc[0, "월"] == 1
    assert df.loc[0, "요일"] == "미상"
    assert df.loc[0, "시간"] == 7
    assert df.loc[0, "지역"] == "서울"
    assert df.loc[0, "도로형태"] == "교차로"
    assert df.loc[0, "사고건수"] == 1
