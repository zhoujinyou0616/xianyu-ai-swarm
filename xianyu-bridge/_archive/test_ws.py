"""WS test with matching device_id"""
import asyncio, websockets, json, sys, io, uuid, time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

TOKEN = "oauth_k1:RejVa87P5G629K9FJI+cPNXr4LUvnhDG+fheeEBK7CeCdYCXeV6y2gnXYeBfB9ZjqEJRcae7yLUehbFzVNShkA=="
DEVICE_ID = "xianyu_bridge_device_001"
COOKIE = "unb=734100362; _m_h5_tk=e4037fecc5d2c6890b8823c398d6b571_1774696474358; _m_h5_tk_enc=4a571e74df5d09f1ac1f4c63505b8ae3; t=f26926ae68a970f3226dde779b57467c; _tb_token_=f9ee33e883ad4; cna=+F5OInMRUk4CAd9oLEAwlcOe"

def generate_mid():
    return str(uuid.uuid4()) + " " + str(int(time.time() * 1000))

async def main():
    headers = {
        "Cookie": COOKIE,
        "Host": "wss-goofish.dingtalk.com",
        "Origin": "https://www.goofish.com",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/136.0.0.0 Safari/537.36",
    }

    print("1. Connecting WS...")
    async with websockets.connect(
        "wss://wss-goofish.dingtalk.com/",
        additional_headers=headers,
    ) as ws:
        print("2. Connected!")

        reg = {
            "lwp": "/reg",
            "headers": {
                "cache-header": "app-key token ua wv",
                "app-key": "444e9908a51d1cb236a27862abc769c9",
                "token": TOKEN,
                "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/136.0.0.0 Safari/537.36 DingTalk(2.1.5) OS(Windows/10) DingWeb/2.1.5",
                "dt": "j",
                "wv": "im:3,au:3,sy:6",
                "sync": "0,0;0;0;",
                "did": DEVICE_ID,
                "mid": generate_mid(),
            },
        }
        await ws.send(json.dumps(reg))
        print("3. /reg sent")

        # Wait for reg response
        for i in range(4):
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=5)
                msg = json.loads(raw) if isinstance(raw, str) else None
                if msg:
                    code = msg.get("code")
                    lwp = msg.get("lwp")
                    body = msg.get("body", {})
                    print(f"   [{i}] code={code} lwp={lwp}")
                    text = json.dumps(msg, ensure_ascii=False)
                    print(f"       {text[:300]}")
                else:
                    print(f"   [{i}] binary ({len(raw)} bytes)")
            except asyncio.TimeoutError:
                print(f"   [{i}] timeout")

        # ackDiff
        ack = {
            "lwp": "/r/SyncStatus/ackDiff",
            "headers": {"mid": generate_mid()},
            "body": [{"pipeline": "sync", "tooLong2Tag": "PNM,1", "channel": "sync", "topic": "sync", "highPts": 0, "pts": int(time.time() * 1000) * 1000, "seq": 0, "timestamp": int(time.time() * 1000)}],
        }
        await ws.send(json.dumps(ack))
        print("4. ackDiff sent, listening (30s)...")

        for i in range(6):
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=5)
                msg = json.loads(raw) if isinstance(raw, str) else None
                if msg:
                    text = json.dumps(msg, ensure_ascii=False)
                    print(f"   [{i}] {text[:300]}")
                else:
                    print(f"   [{i}] binary ({len(raw)} bytes)")
            except asyncio.TimeoutError:
                print(f"   [{i}] timeout, heartbeat...")
                await ws.send(json.dumps({"lwp": "/h", "headers": {"mid": generate_mid()}}))

        print("5. Done!")

asyncio.run(main())
