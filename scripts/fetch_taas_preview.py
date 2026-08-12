import json
import re

import requests

BASE = "https://taas.koroad.or.kr"
PAGE_URL = f"{BASE}/gis/mcm/mcl/initMap.do?menuId=GIS_GMP_STS_RSN#"
API_URL = f"{BASE}/gis/srh/ash/selectAccidentInfo.do"

session = requests.Session()
resp = session.get(PAGE_URL, timeout=30)
resp.raise_for_status()
html = resp.text

m = re.search(r'name="_csrf"\s+value="([^"]+)"', html)
csrf = m.group(1) if m else ""

payload = {
    "searchType": "00",
    "pageIndex": 1,
    "zoneYn": False,
    "engnCode": "00",
    "startAcdntYear": "2023",
    "endAcdntYear": "2025",
    "legaldongCode": "11%",
    "acdntGaeCode": "01,02,03,04",
}

headers = {
    "Content-Type": "application/json;charset=UTF-8",
    "X-CSRF-TOKEN": csrf,
    "Referer": PAGE_URL,
}

r = session.post(API_URL, headers=headers, data=json.dumps(payload), timeout=60)
print("status", r.status_code)
r.raise_for_status()
obj = r.json()
rv = obj.get("resultValue", {})
items = rv.get("accidentInfoList", [])
print("total", rv.get("paginationInfo", {}).get("totalRecordCount"))
print("page_size", len(items))
print("keys", list(items[0].keys()) if items else [])
print("first", items[0] if items else None)
