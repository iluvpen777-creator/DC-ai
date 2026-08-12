import os
import sys

sys.path.insert(0, r"c:\Users\USER\Desktop\제8회 한국코드페어\GuardianRoadAI")
from app.services.data_service import load_raw_data

path = r"c:\Users\USER\Desktop\제8회 한국코드페어\GuardianRoadAI\data\raw\CarAccident.xlsx"
print("exists", os.path.exists(path))
df = load_raw_data("data/raw/CarAccident.xlsx")
print("shape", df.shape)
print(df.head(5).to_string())
print("columns", list(df.columns))
