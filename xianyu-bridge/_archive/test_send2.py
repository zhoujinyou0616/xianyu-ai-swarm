import sys, json, urllib.request, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

body = json.dumps({
    "account_id": "2d6f664f-fba2-418f-a286-0270a644b36d",
    "conversation_id": "59960394107",
    "peer_user_id": "2177065428",
    "content": "bridge ws send test 2"
}).encode("utf-8")

req = urllib.request.Request(
    "http://localhost:13000/api/messages",
    data=body,
    headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer this-is-a-test-secret-key-for-dev-only-32chars-plus",
    },
)

try:
    resp = urllib.request.urlopen(req)
    print("Status:", resp.status)
    print("Response:", resp.read().decode("utf-8"))
except urllib.error.HTTPError as e:
    print("HTTP Error:", e.code, e.read().decode("utf-8"))
except Exception as e:
    print("Error:", e)
