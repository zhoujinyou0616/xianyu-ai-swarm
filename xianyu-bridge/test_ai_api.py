import urllib.request, json

base = "http://localhost:13000"
headers = {"Authorization": "Bearer this-is-a-test-secret-key-for-dev-only-32chars-plus", "Content-Type": "application/json"}

# Test GET /api/settings/llm
try:
    req = urllib.request.Request(f"{base}/api/settings/llm", headers=headers)
    resp = urllib.request.urlopen(req)
    print(f"GET /api/settings/llm: {resp.status}")
    print(json.loads(resp.read()))
except Exception as e:
    print(f"GET /api/settings/llm ERROR: {e}")
    if hasattr(e, 'read'): print(e.read().decode()[:300])

# Test POST /api/settings/llm
try:
    data = json.dumps({"provider":"dashscope","base_url":"https://ark.cn-beijing.volces.com/api/v3","api_key":"74378c22-4bf8-4280-9f1a-40c31aee8a30","model_fast":"ep-20260328150119-jm75g"}).encode()
    req = urllib.request.Request(f"{base}/api/settings/llm", data=data, headers=headers, method="POST")
    resp = urllib.request.urlopen(req)
    print(f"\nPOST /api/settings/llm: {resp.status}")
    print(json.loads(resp.read()))
except Exception as e:
    print(f"\nPOST /api/settings/llm ERROR: {e}")
    if hasattr(e, 'read'): print(e.read().decode()[:300])

# Test GET /api/settings/strategy
try:
    req = urllib.request.Request(f"{base}/api/settings/strategy", headers=headers)
    resp = urllib.request.urlopen(req)
    print(f"\nGET /api/settings/strategy: {resp.status}")
    print(json.loads(resp.read()))
except Exception as e:
    print(f"\nGET /api/settings/strategy ERROR: {e}")
    if hasattr(e, 'read'): print(e.read().decode()[:300])

# Test POST /api/mode/toggle
try:
    req = urllib.request.Request(f"{base}/api/mode/toggle", data=b"{}", headers=headers, method="POST")
    resp = urllib.request.urlopen(req)
    print(f"\nPOST /api/mode/toggle: {resp.status}")
    print(json.loads(resp.read()))
except Exception as e:
    print(f"\nPOST /api/mode/toggle ERROR: {e}")
    if hasattr(e, 'read'): print(e.read().decode()[:300])
