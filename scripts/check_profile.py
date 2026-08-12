import json
import urllib.request
req = urllib.request.Request('http://127.0.0.1:8000/api/profile')
with urllib.request.urlopen(req, timeout=30) as r:
    data = json.load(r)
    print(json.dumps({
        'region_scope': data.get('region_scope'),
        'road_type_scope': data.get('road_type_scope'),
        'weekday_scope': data.get('weekday_scope'),
        'time_scope': data.get('time_scope'),
        'resolved_mapping': data.get('resolved_mapping'),
    }, ensure_ascii=False, indent=2))
