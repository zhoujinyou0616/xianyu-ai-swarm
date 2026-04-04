"""Minimal WS test - websockets 13.x (extra_headers)"""
import asyncio, websockets, json, sys, io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

TOKEN = "oauth_k1:RejVa87P5G629K9FJI+cPNXr4LUvnhDG+fheeEBK7CeCdYCXeV6y2gnXYeBfB9ZjqEJRcae7yLUehbFzVNShkA=="
COOKIE = "unb=734100362; _m_h5_tk=e4037fecc5d2c6890b8823c398d6b571_1774696474358; t=f26926ae68a970f3226dde779b57467c; _tb_token_=f9ee33e883ad4; cna=+F5OInMRUk4CAd9oLEAwlcOe"

async def main():
    print(f"websockets: {websockets.__version__}", flush=True)
    headers = {
        "Cookie": COOKIE,
        "Origin": "https://www.goofish.com",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/136.0.0.0 Safari/537.36",
    }
    async with websockets.connect(
        "wss://wss-goofish.dingtalk.com/",
        extra_headers=headers,
    ) as ws:
        print("Connected!", flush=True)
        reg = {"lwp": "/reg", "headers": {"token": TOKEN, "app-key": "444e9908a51d1cb236a27862abc769c9"}}
        await ws.send(json.dumps(reg))
        print("Reg sent", flush=True)
        try:
            raw = await asyncio.wait_for(ws.recv(), timeout=15)
            if isinstance(raw, str):
                msg = json.loads(raw)
                print(f"RESP: code={msg.get('code')} body_reason={msg.get('body',{}).get('reason','')}", flush=True)
            else:
                print(f"BINARY: {len(raw)} bytes", flush=True)
        except asyncio.TimeoutError:
            print("TIMEOUT (15s)", flush=True)

asyncio.run(main())
