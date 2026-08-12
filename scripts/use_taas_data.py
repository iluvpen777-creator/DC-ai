import json
import sys
from pathlib import Path

sys.path.insert(0, r"c:\Users\USER\Desktop\제8회 한국코드페어\GuardianRoadAI")

from app.services.data_service import save_normalized_taas_data

records_path = Path(r"c:\Users\USER\Desktop\제8회 한국코드페어\GuardianRoadAI\scripts\taas_preview_out.txt")
output_path = "data/raw/taas_normalized.csv"

if records_path.exists():
    content = records_path.read_text(encoding="utf-8", errors="ignore")
    print("preview log exists, but raw JSON payload was not persisted")
    print("use this script with a parsed record list from your collector")

# Example: pass a list of dict records from your collector here.
example_records = [
    {
        "acdnt_year": "2023",
        "acdnt_dd_dc": "2023년 1월",
        "occrrnc_time_code": "07",
        "city_idt_dc": "서울",
        "road_stle_dc": "교차로",
    }
]

path = save_normalized_taas_data(example_records, output_path)
print(path)
