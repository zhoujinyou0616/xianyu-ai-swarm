"""Exact XianyuAutoAgent WS protocol test"""
import asyncio, websockets, json, sys, io, uuid, time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

TOKEN = "oauth_k1:RejVa87P5G629K9FJI+cPNXr4LUvnhDG+fheeEBK7CeCdYCXeV6y2gnXYeBfB9ZjqEJRcae7yLUehbFzVNShkA=="
COOKIE = (
    "_m_h5_tk=e4037fecc5d2c6890b8823c398d6b571_1774696474358; "
    "_m_h5_tk_enc=4a571e74df5d09f1ac1f4c63505b8ae3; "
    "t=f26926ae68a970f3226dde779b57467c; "
    "_tb_token_=f9ee33e883ad4; "
    "cna=+F5OInMRUk4CAd9oLEAwlcOe; "
    "unb=734100362"
)
DEVICE_ID = "xianyu_bridge_device_001"

def mid():
    return str(uuid.uuid4()) + " " + str(int(time.time() * 1000))

async def main():
    headers = {
        "Cookie": COOKIE,
        "Host": "wss-goofish.dingtalk.com",
        "Connection": "Upgrade",
        "Pragma": "no-cache",
        "Cache-Control": "no-cache",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/136.0.0.0 Safari/537.36",
        "Origin": "https://www.goofish.com",
        "Accept-Encoding": "gzip, deflate, br, zstd",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }

    print("Connecting...", flush=True)
    async with websockets.connect("wss://wss-goofish.dingtalk.com/", additional_headers=headers) as ws:
        print("Connected!", flush=True)

        # Init (exact XianyuAutoAgent format)
        msg = {
            "lwp": "/reg",
            "headers": {
                "cache-header": "app-key token ua wv",
                "app-key": "444e9908a51d1cb236a27862abc769c9",
                "token": TOKEN,
                "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/136.0.0.0 Safari/537.36 DingTalk(2.1.5) OS(Windows/10) Browser(Chrome/136.0.0.0) DingWeb/2.1.5 IMPaaS DingWeb/2.1.5",
                "dt": "j",
                "wv": "im:3,au:3,sy:6",
                "sync": "0,0;0;0;",
                "did": DEVICE_ID,
                "mid": mid(),
            }
        }
        await ws.send(json.dumps(msg))
        await asyncio.sleep(1)

        msg2 = {
            "lwp": "/r/SyncStatus/ackDiff",
            "headers": {"mid": mid()},
            "body": [{"pipeline": "sync", "tooLong2Tag": "PNM,1", "channel": "sync", "topic": "sync", "highPts": 0, "pts": int(time.time() * 1000) * 1000, "seq": 0, "timestamp": int(time.time() * 1000)}]
        }
        await ws.send(json.dumps(msg2))
        print("Init done, listening...", flush=True)

        # Start heartbeat task
        async def heartbeat():
            while True:
                await asyncio.sleep(15)
                hb = {"lwp": "/h", "headers": {"mid": mid()}}
                await ws.send(json.dumps(hb))
                print(f"  [hb] sent", flush=True)

        hb_task = asyncio.create_task(heartbeat())

        # Main loop (exact XianyuAutoAgent style: async for message in ws)
        try:
            count = 0
            async for message in ws:
                count += 1
                try:
                    data = json.loads(message)
                    lwp = data.get("lwp", "?")
                    code = data.get("code", "?")
                    text = json.dumps(data, ensure_ascii=False)
                    print(f"  [{count}] lwp={lwp} code={code}: {text[:300]}", flush=True)
                except json.JSONDecodeError:
                    print(f"  [{count}] raw: {message[:200]}", flush=True)

                if count >= 20:
                    break
        except websockets.exceptions.ConnectionClosed:
            print("Connection closed!", flush=True)
        finally:
            hb_task.cancel()

        print(f"Done! Received {count} messages", flush=True)

asyncio.run(main())
