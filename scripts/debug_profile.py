import sys
import traceback

sys.path.insert(0, r"c:\Users\USER\Desktop\제8회 한국코드페어\GuardianRoadAI")
from app.services.training_service import refresh_profile_report

try:
    result = refresh_profile_report()
    with open(r"c:\Users\USER\Desktop\제8회 한국코드페어\GuardianRoadAI\scripts\debug_profile_out.txt", "w", encoding="utf-8") as f:
        f.write(str(result))
except Exception as e:
    with open(r"c:\Users\USER\Desktop\제8회 한국코드페어\GuardianRoadAI\scripts\debug_profile_out.txt", "w", encoding="utf-8") as f:
        traceback.print_exc(file=f)
