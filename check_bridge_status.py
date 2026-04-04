import urllib.request
import json

def check_bridge_status():
    url = 'http://localhost:13000'
    token = 'change-me'  # Default token
    
    try:
        # First check if the bridge is accessible
        req = urllib.request.Request(url + '/api/health')
        resp = urllib.request.urlopen(req, timeout=10)
        health_data = json.loads(resp.read())
        print(f"Bridge health: {health_data}")
        
        # Now check for pending events
        req = urllib.request.Request(url + '/api/events/pending')
        req.add_header('Authorization', 'Bearer ' + token)
        resp = urllib.request.urlopen(req, timeout=10)
        data = json.loads(resp.read())
        
        # Handle both list and dict responses
        if isinstance(data, list):
            events = data
        else:
            events = data.get('items', [])
        
        if not events:
            print(f"0 pending events")
            return False
        else:
            print(f'{len(events)} pending events')
            for event in events[:5]:
                event_type = event.get('event_type', 'Unknown')
                payload = event.get('payload', '')[:100]
                print(f"{event_type}: {payload}")
            return True
            
    except Exception as e:
        print(f"Error: {e}")
        return False

if __name__ == "__main__":
    check_bridge_status()