import urllib.request
import json

url = 'http://localhost:13000'

# Try the correct events/pending endpoint
try:
    req = urllib.request.Request(url + '/api/events/pending')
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
            
except urllib.error.HTTPError as e:
    print(f"HTTP Error {e.code}: {e.reason}")
except urllib.error.URLError as e:
    print(f"Connection failed: {e}")
except Exception as e:
    print(f"Error: {e}")