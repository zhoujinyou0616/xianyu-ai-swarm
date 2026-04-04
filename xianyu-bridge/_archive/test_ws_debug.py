"""Quick WS debug - check websockets version and connection"""
import asyncio, websockets, json, sys, io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

COOKIE = "unb=734100362; _m_h5_tk=e4037fecc5d2c6890b8823c398d6b571_1774696474358; _m_h5_tk_enc=4a571e74df5d09f1ac1f4c63505b8ae3; t=f26926ae68a970f3226dde779b57467c; _tb_token_=f9ee33e883ad4; cna=+F5OInMRUk4CAd9oLEAwlcOe"
TOKEN = "oauth_k1:ldSpvaWZcnC4//SRrDEp4+IgOLrXEu3VWpd94as7oQGCdYCXeV6y2gnXYeBfB9Zj1xQHJ3UH93mp0Na3BDXT/w=="

async def main():
    print(f"websockets version: {websockets.__version__}")

    headers = {
        "Cookie": COOKIE,
        "Host": "wss-goofish.dingtalk.com",
        "Origin": "https://www.goofish.com",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/136.0.0.0 Safari/537.36",
    }

    print("Connecting...")
    async with websockets.connect(
        "wss://wss-goofish.dingtalk.com/",
        additional_headers=headers,
    ) as ws:
        print(f"Connected! Protocol: {ws.subprotocol}")
        print(f"State: {ws.state}")

        # Send reg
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
                "did": "bridge_dev_001",
                "mid": "test-001 " + str(int(asyncio.get_event_loop().time() * 1000)),
            },
        }
        await ws.send(json.dumps(reg))
        print("Reg sent!")

        # Try to recv with longer timeout
        for i in range(6):
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=10)
                if isinstance(raw, bytes):
                    print(f"[{i}] binary: {len(raw)} bytes")
                else:
                    print(f"[{i}] text: {raw[:300]}")
            except asyncio.TimeoutError:
                print(f"[{i}] timeout 10s, state={ws.state}")

        print(f"Final state: {ws.state}")

asyncio.run(main())
