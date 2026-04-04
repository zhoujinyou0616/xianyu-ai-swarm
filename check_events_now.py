import urllib.request
import json
import os

url = os.environ.get('XIANYU_BRIDGE_URL', 'http://localhost:13000')
token = os.environ.get('XIANYU_BRIDGE_SECRET', 'change-me')

req = urllib.request.Request(url + '/api/events/pending')
req.add_header('Authorization', 'Bearer ' + token)

try:
    resp = urllib.request.urlopen(req, timeout=10)
    data = json.loads(resp.read())
    
    if isinstance(data, list):
        events = data
    else:
        events = data.get('items', [])
    
    print(f'{len(events)} pending events')
    
    if events:
        for event in events[:5]:
            event_type = event.get('event_type', 'Unknown')
            payload = event.get('payload', '')[:100]
            print(f"{event_type}: {payload}")
    
except Exception as e:
    print(f"Error checking events: {e}")