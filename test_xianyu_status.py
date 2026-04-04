import urllib.request
import os
import json

url = os.environ.get('XIANYU_BRIDGE_URL', 'http://localhost:13000')
token = os.environ.get('XIANYU_BRIDGE_SECRET', 'change-me')

print(f"Checking URL: {url}")
print(f"Token configured: {token != 'change-me'}")

try:
    req = urllib.request.Request(url + '/api/events/pending')
    req.add_header('Authorization', 'Bearer ' + token)
    resp = urllib.request.urlopen(req, timeout=10)
    data = json.loads(resp.read().decode('utf-8'))
    
    events = data if isinstance(data, list) else data.get('items', [])
    print(f'{len(events)} pending events')
    
    if events:
        for i, e in enumerate(events[:5]):
            event_type = e.get('event_type', 'Unknown')
            payload = e.get('payload', '')[:100]
            print(f"{event_type}: {payload}")
            if i < len(events[:5]) - 1:
                print("---")
    else:
        print("No pending events")
        
except Exception as e:
    print(f"Error: {str(e)}")
    if "401" in str(e):
        print("Authentication error - check if XIANYU_BRIDGE_SECRET is correctly configured")
    elif "Connection refused" in str(e):
        print("Connection error - check if Xianyu Bridge service is running on port 13000")