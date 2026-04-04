import urllib.request
import os
import json

url = os.environ.get('XIANYU_BRIDGE_URL', 'http://localhost:13000')
token = os.environ.get('XIANYU_BRIDGE_SECRET', 'change-me')

req = urllib.request.Request(url + '/api/events/pending')
req.add_header('Authorization', 'Bearer ' + token)

try:
    resp = urllib.request.urlopen(req, timeout=10)
    data = json.loads(resp.read())
    events = data if isinstance(data, list) else data.get('items', [])
    
    if not events:
        print('0 pending events')
    else:
        print(f'{len(events)} pending events')
        for e in events[:5]:
            event_type = e.get('event_type', 'Unknown')
            payload = e.get('payload', '')[:100]
            print(f"{event_type}: {payload}")
            
except urllib.error.URLError as e:
    print(f"Connection failed: {e}")
except Exception as e:
    print(f"Error: {e}")