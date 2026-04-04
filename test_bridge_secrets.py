import urllib.request
import json

# Try with different possible secret keys
possible_secrets = [
    "change-me-in-env",  # from docker-compose
    "change-me",        # default in our script
    "xianyu-gateway-secret-token-2024",  # from xianyu.env
]

url = "http://localhost:13000/api/events/pending"

for secret in possible_secrets:
    try:
        req = urllib.request.Request(url)
        req.add_header('Authorization', 'Bearer ' + secret)
        resp = urllib.request.urlopen(req, timeout=10)
        data = json.loads(resp.read())
        
        events = data if isinstance(data, list) else data.get('items', [])
        
        print(f"Secret '{secret}' works!")
        print(f'Pending events: {len(events)}')
        
        if events:
            for i, e in enumerate(events[:5]):
                event_type = e.get('event_type', 'unknown')
                payload = e.get('payload', '')[:100]
                print(f'{i+1}. {event_type}: {payload}')
        break
        
    except Exception as e:
        print(f"Secret '{secret}' failed: {str(e)}")