import urllib.request
import json

url = "http://localhost:13000/api/events/pending"

try:
    # Try without authentication first
    req = urllib.request.Request(url)
    resp = urllib.request.urlopen(req, timeout=10)
    data = json.loads(resp.read())
    
    events = data if isinstance(data, list) else data.get('items', [])
    
    print(f'Pending events: {len(events)}')
    
    if events:
        for i, e in enumerate(events[:5]):
            event_type = e.get('event_type', 'unknown')
            payload = e.get('payload', '')[:100]
            print(f'{i+1}. {event_type}: {payload}')
    else:
        print("No pending events found")
        
except urllib.error.HTTPError as e:
    if e.code == 401:
        print("Authentication required (401 Unauthorized)")
    else:
        print(f"HTTP Error {e.code}: {e.reason}")
except urllib.error.URLError as e:
    print(f"URL Error: {e.reason}")
except Exception as e:
    print(f"Error: {e}")