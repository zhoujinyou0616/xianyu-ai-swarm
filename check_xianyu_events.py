import urllib.request
import os
import json

# Get environment variables with defaults
url = os.environ.get('XIANYU_BRIDGE_URL', 'http://localhost:13000')
token = os.environ.get('XIANYU_BRIDGE_SECRET', 'change-me')

# Make the API request
req = urllib.request.Request(url + '/api/events/pending')
req.add_header('Authorization', 'Bearer ' + token)

try:
    resp = urllib.request.urlopen(req, timeout=10)
    data = json.loads(resp.read())
    
    # Extract events list
    events = data if isinstance(data, list) else data.get('items', [])
    
    # Print results
    if not events:
        print(f'0 pending events')
    else:
        print(f'{len(events)} pending events')
        for i, event in enumerate(events[:5]):
            event_type = event.get('event_type', 'Unknown')
            payload = event.get('payload', '')[:100]
            print(f"{event_type}: {payload}")
            
except Exception as e:
    print(f"Error checking events: {e}")