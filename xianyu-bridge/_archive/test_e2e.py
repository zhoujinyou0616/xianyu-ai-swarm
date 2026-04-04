"""E2E WS test: browser token -> GoofishWSConnection -> listen"""
import asyncio, sys, io, json, time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

TOKEN = "oauth_k1:SUQwPvik4RsIrHfOtsPMd5AYizF1lVxGHgciZ9lxwKEBYDLYvARQuNcDH6WWkQVeFHc4MlSUVnCUdaIZDbk9GA=="
COOKIE = (
    "_m_h5_tk=e4037fecc5d2c6890b8823c398d6b571_1774696474358; "
    "_m_h5_tk_enc=4a571e74df5d09f1ac1f4c63505b8ae3; "
    "t=f26926ae68a970f3226dde779b57467c; "
    "_tb_token_=f9ee33e883ad4; "
    "cna=+F5OInMRUk4CAd9oLEAwlcOe; "
    "unb=734100362"
)
DEVICE_ID = "xianyu_bridge_device_001"
SELLER_USER_ID = "734100362"

async def on_message(msg):
    print(f"[MSG] conv={msg.conversation_id} from={msg.peer_user_id} text={msg.content[:100]}", flush=True)

async def main():
    from xianyu_bridge.ws_connection import GoofishWSConnection
    from xianyu_bridge.mtop_client import LiveToken

    live_token = LiveToken(access_token=TOKEN, device_id=DEVICE_ID)
    print(f"1. Token loaded (device_id={DEVICE_ID})", flush=True)

    ws = GoofishWSConnection(
        raw_cookie=COOKIE,
        live_token=live_token,
        seller_user_id=SELLER_USER_ID,
        on_message=on_message,
    )

    try:
        print("2. Connecting WS...", flush=True)
        await ws.connect()
        print("3. Connected! Listening (2 min)...", flush=True)
        await asyncio.sleep(120)
    except Exception as e:
        print(f"FAILED: {e}", flush=True)
        import traceback
        traceback.print_exc()
    finally:
        await ws.stop()
        print("4. Done", flush=True)

if __name__ == "__main__":
    asyncio.run(main())
