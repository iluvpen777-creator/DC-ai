from pathlib import Path
import pandas as pd

root = Path(__file__).resolve().parents[1]
data_path = root / 'data' / 'raw' / 'traffic_accident_2017_2025.csv'

df = pd.read_csv(data_path)
before = len(df)
duplicates = int(df.duplicated().sum())
if duplicates > 0:
    df = df.drop_duplicates()
    df.to_csv(data_path, index=False)
    after = len(df)
else:
    after = before

print(f'file={data_path}')
print(f'before={before}')
print(f'duplicate_rows={duplicates}')
print(f'after={after}')
