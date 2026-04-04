import urllib.request
import json

url = 'http://localhost:13000'

# Test different endpoints to see what's available
endpoints = ['/api/status', '/api/health', '/api/info', '/', '/docs']

for endpoint in endpoints:
    try:
        req = urllib.request.Request(url + endpoint)
        resp = urllib.request.urlopen(req, timeout=5)
        data = resp.read().decode('utf-8')
        print(f"{endpoint}: {len(data)} bytes - {data[:100]}...")
    except urllib.error.HTTPError as e:
        print(f"{endpoint}: HTTP {e.code}")
    except urllib.error.URLError as e:
        print(f"{endpoint}: Connection failed - {e}")
    except Exception as e:
        print(f"{endpoint}: Error - {e}")