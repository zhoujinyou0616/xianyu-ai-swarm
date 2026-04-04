"""Minimal WS test - same as the one that got 401 response before"""
import asyncio, websockets, json, sys, io, uuid, time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

TOKEN = "oauth_k1:RejVa87P5G629K9FJI+cPNXr4LUvnhDG+fheeEBK7CeCdYCXeV6y2gnXYeBfB9ZjqEJRcae7yLUehbFzVNShkA=="
COOKIE = "unb=734100362; _m_h5_tk=e4037fecc5d2c6890b8823c398d6b571_1774696474358; t=f26926ae68a970f3226dde779b57467c; _tb_token_=f9ee33e883ad4; cna=+F5OInMRUk4CAd9oLEAwlcOe"

def mid():
    return str(uuid.uuid4()) + " " + str(int(time.time() * 1000))

async def main():
    async with websockets.connect(
        "wss://wss-goofish.dingtalk.com/",
        additional_headers={
            "Cookie": COOKIE,
            "Origin": "https://www.goofish.com",
            "User-Agent": "Mozilla/5.0 Chrome/136.0.0.0",
        },
    ) as ws:
        print("Connected!", flush=True)

        # Minimal reg (same as test_ws_debug.py that worked)
        reg = {
            "lwp": "/reg",
            "headers": {
                "token": TOKEN,
                "app-key": "444e9908a51d1cb236a27862abc769c9",
                "did": "xianyu_bridge_device_001",
                "mid": mid(),
            }
        }
        await ws.send(json.dumps(reg))
        print("Reg sent!", flush=True)

        # Wait for response
        try:
            raw = await asyncio.wait_for(ws.recv(), timeout=10)
            msg = json.loads(raw) if isinstance(raw, str) else None
            if msg:
                print(f"Response: code={msg.get('code')}, lwp={msg.get('lwp')}", flush=True)
                text = json.dumps(msg, ensure_ascii=False)
                print(f"Full: {text[:500]}", flush=True)
            else:
                print(f"Binary: {len(raw)} bytes", flush=True)
        except asyncio.TimeoutError:
            print("No response (10s timeout)", flush=True)

        # Send heartbeat
        hb = {"lwp": "/h", "headers": {"mid": mid()}}
        await ws.send(json.dumps(hb))
        print("Heartbeat sent", flush=True)
        try:
            raw = await asyncio.wait_for(ws.recv(), timeout=10)
            msg = json.loads(raw) if isinstance(raw, str) else None
            if msg:
                text = json.dumps(msg, ensure_ascii=False)
                print(f"HB resp: {text[:300]}", flush=True)
            else:
                print(f"HB binary: {len(raw)} bytes", flush=True)
        except asyncio.TimeoutError:
            print("HB: no response (10s)", flush=True)

        print("Done!", flush=True)

asyncio.run(main())
