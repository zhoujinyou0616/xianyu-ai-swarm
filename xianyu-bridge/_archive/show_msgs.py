import sys; sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import json, urllib.request

url = "http://localhost:13000/api/messages?account_id=2d6f664f-fba2-418f-a286-0270a644b36d&conversation_id=59960394107&limit=10"
req = urllib.request.Request(url, headers={"Authorization": "Bearer this-is-a-test-secret-key-for-dev-only-32chars-plus"})
data = json.loads(urllib.request.urlopen(req).read())
for m in data["messages"]:
    direction = m["direction"]
    sender = m["sender_type"]
    content = m["content"]
    track = m["processing_track"]
    time = m["created_at"]
    print(f"[{time}] {direction}/{sender} ({track}): {content}")
