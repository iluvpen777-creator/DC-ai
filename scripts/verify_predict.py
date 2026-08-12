import json
import urllib.request

payload = {
    'values': {
        'region': '서울',
        'month': 1,
        'weekday': '월',
        'road_type': '교차로',
        'hour': 7,
    }
}
req = urllib.request.Request(
    'http://127.0.0.1:8000/api/predict',
    data=json.dumps(payload).encode(),
    headers={'Content-Type': 'application/json'},
    method='POST',
)
with urllib.request.urlopen(req, timeout=30) as r:
    body = r.read().decode('utf-8', 'ignore')
    print(r.status)
    print(body)
