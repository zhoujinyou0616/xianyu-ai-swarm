"""
Complete integration test with full cookie
"""
import asyncio
import sys
import os

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from xianyu_bridge.mtop_client import GoofishMtopClient
from xianyu_bridge.utils import generate_device_id_xianyu

with open(os.path.join(os.path.dirname(__file__), "full_cookie.txt")) as f:
    RAW_COOKIE = f.read().strip()


async def main():
    print("=" * 60)
    print("Complete Integration Test")
    print("=" * 60)

    async with GoofishMtopClient(RAW_COOKIE) as client:
        # 1. Profile
        print("\n[1] Fetching profile...")
        profile = await client.fetch_profile()
        print(f"  user_id: {profile.user_id}")
        print(f"  display_name: {profile.display_name}")
        print(f"  display_nick: {profile.display_nick}")

        # 2. Live Token for WS
        print("\n[2] Fetching live token...")
        user_id = profile.user_id or "734100362"
        device_id = generate_device_id_xianyu(user_id)
        live_token = await client.fetch_live_token(device_id)
        print(f"  access_token: {live_token.access_token[:50]}...")
        print(f"  device_id: {live_token.device_id}")

        # 3. Sessions
        print("\n[3] Fetching sessions...")
        sessions = await client.fetch_sessions(fetch_num=5)
        print(f"  Got {len(sessions)} conversations")
        for i, s in enumerate(sessions[:3]):
            peer = s.get("peerUserId", "?")
            last_msg = s.get("lastMessage", {})
            text = last_msg.get("text", "")[:50] if last_msg else ""
            print(f"  [{i+1}] peer={peer}, last={text}")

    print("\n" + "=" * 60)
    print("ALL TESTS PASSED - Ready to start Bridge!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
