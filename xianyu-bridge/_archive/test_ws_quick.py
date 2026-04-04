"""Quick WS test - confirm server responds"""
import asyncio, websockets, json, sys, io, uuid, time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

TOKEN = "oauth_k1:RejVa87P5G629K9FJI+cPNXr4LUvnhDG+fheeEBK7CeCdYCXeV6y2gnXYeBfB9ZjqEJRcae7yLUehbFzVNShkA=="
COOKIE = "unb=734100362; _m_h5_tk=e4037fecc5d2c6890b8823c398d6b571_1774696474358; t=f26926ae68a970f3226dde779b57467c; _tb_token_=f9ee33e883ad4; cna=+F5OInMRUk4CAd9oLEAwlcOe"

def mid():
    return str(uuid.uuid4()) + " " + str(int(time.time() * 1000))

async def main():
    async with websockets.connect(
        "wss://wss-goofish.dingtalk.com/",
        additional_headers={"Cookie": COOKIE, "Origin": "https://www.goofish.com", "User-Agent": "Mozilla/5.0 Chrome/136.0.0.0"},
    ) as ws:
        print("Connected!", flush=True)

        # Test 1: Minimal reg with mismatched did (should get 401)
        reg = {"lwp": "/reg", "headers": {"token": TOKEN, "app-key": "444e9908a51d1cb236a27862abc769c9", "did": "wrong_did", "mid": mid()}}
        await ws.send(json.dumps(reg))
        raw = await asyncio.wait_for(ws.recv(), timeout=5)
        msg = json.loads(raw)
        print(f"Test1 (wrong did): code={msg.get('code')}, reason={msg.get('body',{}).get('reason','')}", flush=True)

        # Test 2: Reg with correct did
        reg2 = {"lwp": "/reg", "headers": {
            "cache-header": "app-key token ua wv",
            "app-key": "444e9908a51d1cb236a27862abc769c9",
            "token": TOKEN,
            "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/136.0.0.0 DingTalk(2.1.5) OS(Windows/10) DingWeb/2.1.5",
            "dt": "j", "wv": "im:3,au:3,sy:6",
            "sync": "0,0;0;0;",
            "did": "xianyu_bridge_device_001",
            "mid": mid(),
        }}
        await ws.send(json.dumps(reg2))
        print("Test2 (correct did): sent, waiting...", flush=True)

        # Wait up to 15s for any message
        for i in range(3):
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=5)
                msg = json.loads(raw) if isinstance(raw, str) else {"binary": len(raw)}
                text = json.dumps(msg, ensure_ascii=False)
                print(f"  [{i}] {text[:300]}", flush=True)
            except asyncio.TimeoutError:
                print(f"  [{i}] timeout", flush=True)

        # Test 3: Send heartbeat, check response
        hb = {"lwp": "/h", "headers": {"mid": mid()}}
        await ws.send(json.dumps(hb))
        print("Test3 (heartbeat): sent", flush=True)
        try:
            raw = await asyncio.wait_for(ws.recv(), timeout=5)
            msg = json.loads(raw) if isinstance(raw, str) else {"binary": len(raw)}
            text = json.dumps(msg, ensure_ascii=False)
            print(f"  hb resp: {text[:200]}", flush=True)
        except asyncio.TimeoutError:
            print(f"  hb resp: timeout (no heartbeat response!)", flush=True)

        print("Done!", flush=True)

asyncio.run(main())
