import json
import re
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import requests

ROOT = Path(r"c:\Users\USER\Desktop\제8회 한국코드페어\GuardianRoadAI")
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

OUTPUT_PATH = ROOT / "data" / "raw" / "CarAccident.csv"
LEGACY_OUTPUT_PATH = ROOT / "data" / "raw" / "traffic_accident_2017_2025.csv"
BASE = "https://taas.koroad.or.kr"
PAGE_URL = f"{BASE}/gis/mcm/mcl/initMap.do?menuId=GIS_GMP_STS_RSN#"
API_URL = f"{BASE}/gis/srh/ash/selectAccidentInfo.do"

YEAR_WINDOWS = [(2017, 2019), (2020, 2022), (2023, 2025)]
EXPECTED_COLUMNS = [
    "구분번호",
    "발생년월",
    "주야",
    "시군구",
    "사고내용",
    "사망자수",
    "중상자수",
    "경상자수",
    "부상신고자수",
    "사고유형",
    "법규위반",
    "노면상태",
    "기상상태",
    "도로형태",
    "년도",
]


def _get_csrf_token(session: requests.Session) -> str:
    response = session.get(PAGE_URL, timeout=30)
    response.raise_for_status()
    match = re.search(r'name="_csrf"\s+value="([^"]+)"', response.text)
    return match.group(1) if match else ""


def _request_page(session: requests.Session, csrf: str, start_year: int, end_year: int, page_index: int) -> dict[str, Any]:
    payload = {
        "searchType": "00",
        "pageIndex": page_index,
        "zoneYn": False,
        "engnCode": "00",
        "startAcdntYear": str(start_year),
        "endAcdntYear": str(end_year),
        "legaldongCode": "11%",
        "acdntGaeCode": "01,02,03,04",
        "pageUnit": 1000,
    }
    headers = {
        "Content-Type": "application/json;charset=UTF-8",
        "X-CSRF-TOKEN": csrf,
        "Referer": PAGE_URL,
    }
    response = session.post(API_URL, headers=headers, data=json.dumps(payload), timeout=60)
    response.raise_for_status()
    return response.json()


def _normalize_items(items: list[dict[str, Any]]) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    for item in items:
        rows.append(
            {
                "구분번호": item.get("acdnt_no"),
                "발생년월": item.get("acdnt_dd_dc"),
                "주야": item.get("occrrnc_time_dc"),
                "시군구": item.get("legaldong_name") or item.get("city_idt_dc") or item.get("legaldong_code"),
                "사고내용": item.get("acdnt_des"),
                "사망자수": pd.to_numeric(item.get("dprs_cnt"), errors="coerce"),
                "중상자수": pd.to_numeric(item.get("sep_cnt"), errors="coerce"),
                "경상자수": pd.to_numeric(item.get("slp_cnt"), errors="coerce"),
                "부상신고자수": pd.to_numeric(item.get("inj_aplcnt_cnt"), errors="coerce"),
                "사고유형": item.get("acdnt_dc"),
                "법규위반": item.get("lrg_violt_1_dc"),
                "노면상태": item.get("rdse_sttus_dc"),
                "기상상태": item.get("wether_sttus_dc"),
                "도로형태": item.get("road_stle_dc"),
                "년도": item.get("acdnt_year"),
            }
        )
    if not rows:
        return pd.DataFrame(columns=EXPECTED_COLUMNS)
    df = pd.DataFrame(rows)
    return df.loc[:, EXPECTED_COLUMNS]


def download_year_window(start_year: int, end_year: int) -> pd.DataFrame:
    session = requests.Session()
    csrf = _get_csrf_token(session)
    frames: list[pd.DataFrame] = []
    page_index = 1

    while True:
        payload = _request_page(session, csrf, start_year, end_year, page_index)
        result_value = payload.get("resultValue", {})
        items = result_value.get("accidentInfoList", [])
        if not items:
            break
        frames.append(_normalize_items(items))
        if len(items) < 1000:
            break
        page_index += 1

    if not frames:
        return pd.DataFrame(columns=EXPECTED_COLUMNS)
    return pd.concat(frames, ignore_index=True)


def build_dataset() -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    for start_year, end_year in YEAR_WINDOWS:
        print(f"downloading years {start_year}~{end_year}")
        window_df = download_year_window(start_year, end_year)
        if not window_df.empty:
            frames.append(window_df)
    if not frames:
        raise RuntimeError("No accident records were collected")
    combined = pd.concat(frames, ignore_index=True)
    combined = combined.drop_duplicates()
    numeric_cols = ["사망자수", "중상자수", "경상자수", "부상신고자수"]
    for column in numeric_cols:
        combined[column] = pd.to_numeric(combined[column], errors="coerce")
    return combined


def main() -> None:
    df = build_dataset()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUTPUT_PATH, index=False, encoding="utf-8-sig")
    df.to_csv(LEGACY_OUTPUT_PATH, index=False, encoding="utf-8-sig")
    print(f"saved combined dataset to {OUTPUT_PATH}")
    print(f"saved legacy dataset to {LEGACY_OUTPUT_PATH}")
    print(df.head())
    print("rows", len(df))
    print("years", sorted({int(str(v)[:4]) for v in df["년도"].astype(str).tolist() if str(v)[:4].isdigit()}))


if __name__ == "__main__":
    main()
