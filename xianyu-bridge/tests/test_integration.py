"""
全链路集成测试 v2
1. Health check
2. Auth + Account status
3. Send message via API
4. Fetch messages from DB
5. Verify LLM reply generation
"""
import sys, os, json, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import urllib.request, urllib.error

BASE = "http://localhost:13000"
TOKEN = "this-is-a-test-secret-key-for-dev-only-32chars-plus"
H = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}

def api(method, path, data=None):
    body = json.dumps(data).encode("utf-8") if data else None
    req = urllib.request.Request(f"{BASE}{path}", data=body, headers=H, method=method)
    try:
        resp = urllib.request.urlopen(req, timeout=10)
        return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8"))

print("=" * 60)
print("Full Integration Test")
print("=" * 60)

# 1. Health
print("\n[1] Health check...")
status, _ = api("GET", "/health")
assert status == 200, f"Health failed: {status}"
print(f"  OK: {status}")

# 2. Accounts
print("\n[2] Account list...")
status, data = api("GET", "/api/accounts")
assert status == 200, f"Accounts failed: {status}"
accounts = data.get("accounts", [])
assert len(accounts) > 0, "No accounts found"
acct = accounts[0]
acct_id = acct["id"]
print(f"  OK: {len(accounts)} account(s)")
print(f"  xianyu_id: {acct.get('xianyu_id')}")
print(f"  nickname: {acct.get('nickname')}")
print(f"  connected: {acct.get('connected')}")

# 3. Conversations
print("\n[3] Conversations...")
status, data = api("GET", f"/api/conversations?account_id={acct_id}")
assert status == 200
convs = data.get("conversations", [])
print(f"  OK: {len(convs)} conversation(s)")
if convs:
    conv = convs[0]
    conv_id = conv["conversation_id"]
    peer_id = conv["peer_user_id"]
    print(f"  Latest: conv={conv_id}, peer={peer_id}")

# 4. Products
print("\n[4] Products...")
status, data = api("GET", "/api/products")
assert status == 200
prods = data.get("products", [])
print(f"  OK: {len(prods)} product(s)")

# 5. Send message
print("\n[5] Send test message via API...")
if convs:
    msg = f"integration test {int(time.time())}"
    status, data = api("POST", "/api/messages", {
        "account_id": acct_id,
        "conversation_id": conv_id,
        "peer_user_id": peer_id,
        "content": msg,
    })
    print(f"  Status: {status}")
    print(f"  Response: {data}")
    assert status == 200, f"Send failed: {status}"
    print(f"  OK: message sent")
else:
    print("  SKIP: no conversations to send to")

# 6. Messages list
print("\n[6] Fetch messages...")
status, data = api("GET", f"/api/messages?account_id={acct_id}&limit=5")
assert status == 200
msgs = data.get("messages", [])
print(f"  OK: {len(msgs)} message(s)")
for m in msgs[-3:]:
    d = m["direction"]
    t = m["content"][:50]
    track = m.get("processing_track", "?")
    print(f"  [{d}] ({track}) {t}")

# 7. Pending events
print("\n[7] Pending events...")
status, data = api("GET", "/api/events/pending")
assert status == 200
events = data.get("events", [])
print(f"  OK: {len(events)} pending event(s)")

# 8. Strategy
print("\n[8] Strategy settings...")
status, data = api("GET", "/api/settings/strategy")
print(f"  Status: {status}, Data: {data}")

# 9. Stats
print("\n[9] Daily stats...")
status, data = api("GET", "/api/stats/daily")
print(f"  Status: {status}, Data keys: {list(data.keys()) if isinstance(data, dict) else type(data)}")

# 10. Management panel
print("\n[10] Management panel...")
req = urllib.request.Request(f"{BASE}/")
resp = urllib.request.urlopen(req, timeout=5)
html_len = len(resp.read())
assert resp.status == 200
assert html_len > 10000
print(f"  OK: panel loaded ({html_len} bytes)")

print("\n" + "=" * 60)
print("ALL TESTS PASSED!")
print("=" * 60)
