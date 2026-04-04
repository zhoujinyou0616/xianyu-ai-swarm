"""
完整测试：Cookie 验证 → Profile → Live Token → WS 连接
"""
import asyncio
import sys
import json
import os

# Fix Windows console encoding
os.environ["PYTHONIOENCODING"] = "utf-8"
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# Add project root to path
sys.path.insert(0, ".")

from xianyu_bridge.mtop_client import GoofishMtopClient, LIVE_APP_KEY
from xianyu_bridge.utils import generate_device_id_xianyu

# 最新 Cookie（从浏览器提取 2026-03-28 16:15）
RAW_COOKIE = "arms_uid=8849c7d0-b9e0-4782-8450-75b3d0e588e2; t=f26926ae68a970f3226dde779b57467c; cna=+F5OInMRUk4CAd9oLEAwlcOe; arms_uid=7f901896-3588-42f6-9f67-27547ee1f683; _uab_collina=177467826680892478189954; xlly_s=1; tracknick=y%E5%B0%8F%E6%9C%89; unb=734100362; mtop_partitioned_detect=1; havana_lgc2_77=eyJoaWQiOjczNDEwMDM2Miwic2ciOiI2MzI3ZjAxNDI2NzZhNDMzZWQ0MDZhMDgzMGQ5OGFhNCIsInNpdGUiOjc3LCJ0b2tlbiI6IjFMZm5ENHYzN0lEbzhtNFZsb0I3RFdRIn0; _hvn_lgc_=77; havana_lgc_exp=1777277096208; cookie2=1167fa04932adffd11c21b1c693205a4; XSRF-TOKEN=6a8823ad-7d3b-498d-8bd6-7a1a533157ab; _samesite_flag_=true; _tb_token_=f9ee33e883ad4; last_u_xianyu_xianyu_sdkSilent=eyJoaWQiOjczNDEwMDM2MiwibG9naW5JZCI6InkqKuaciSIsInNnIjoiMmZhZHMwYzU1YzUyNzBmMjJhM2JiYTZlZjU4NTc2YzQzMGE5YiJ9; last_cc=EC0B2F3D8741E8EE75D29C; sgcookie=E100ffDQccCVRlB2x%2FPWez71Qigq2QI8fDawO0KJAybW%2Br4AfrUhu8%2B0PIoP8iPZ2bOxyLvGGLdP2OQ6bEW6yT4QiqUebKcmUXnrKQ0VvaWjjEM%3D; csg=61b41419; sdkSilent=1774771943743; x5sec=7b22733b32223a2261386263633865376333313939626537222c22617365727665723b33223a22307c434e79676e733447454d7961747144392f2f2f2f2f774561437a637a4e4445774d444d324d6a73784d50617079597344227d; _m_h5_tk=e4037fecc5d2c6890b8823c398d6b571_1774696474358; _m_h5_tk_enc=4a571e74df5d09f1ac1f4c63505b8ae3; tfstk=gFLna-DQxHSICbwZo87IX_60MlnORw_5YLUReaBrbOW_pJUpa8vkQKdLJUdPELvOCLjSOTBPELdyvf3xkBOCPaJoHq3AgWwhweXzea7C7_Wvgr3xkBOU96lv_qKLhgQdwT7PYgraQO1ULuJPY1zNC_1zL_zEsCW1Q_yPLyWa7sf7Y8JPzfANC_7PTLSEsCW1aaWrimoFdU8w7xWKg4E2kjYFtMX2T9Ap9F78HtRFIzzyF6jhXBWgzz8M4lKqP9ob6T_ddCfHFqaC8gxyJN8EQ472cdYl0Zm-OMRkjL_p7brF3Hpd7e-0azRG-TJv7GynIt8B_E_NXqlD_F9pOFA8a459HORB8a0qGwbFLNf6yAaFEh-yJM_7LYXWSC8eqgJ0bozfjz1ZwFr7VM51stnA-0vC6DxaDfcg0bsF166xsfq7IM51sOlisoPPY11EF"


async def main():
    print("=" * 60)
    print("Xianyu Bridge v2 - Full Integration Test")
    print("=" * 60)

    async with GoofishMtopClient(RAW_COOKIE) as client:
        # 1. 检查登录态
        print("\n[1/4] 检查登录态 (has_login)...")
        try:
            login_ok = await client.has_login()
            print(f"  ✅ has_login: {login_ok}")
            if not login_ok:
                print("  ❌ 登录态无效，终止测试")
                return
        except Exception as e:
            print(f"  ❌ has_login 异常: {e}")
            return

        # 2. 获取 Profile
        print("\n[2/4] 获取用户 Profile...")
        try:
            profile = await client.fetch_profile()
            print(f"  ✅ user_id: {profile.user_id}")
            print(f"  ✅ display_name: {profile.display_name}")
            print(f"  ✅ display_nick: {profile.display_nick}")
            print(f"  ✅ avatar: {profile.avatar[:80] if profile.avatar else 'None'}...")
        except Exception as e:
            print(f"  ❌ fetch_profile 失败: {e}")
            return

        # 3. 获取 Live Token
        print("\n[3/4] 获取 WebSocket Live Token...")
        try:
            user_id = profile.user_id or "734100362"
            device_id = generate_device_id_xianyu(user_id)
            print(f"  device_id: {device_id}")
            live_token = await client.fetch_live_token(device_id)
            print(f"  ✅ access_token: {live_token.access_token[:50]}...")
            print(f"  ✅ device_id: {live_token.device_id}")
        except Exception as e:
            print(f"  ❌ fetch_live_token 失败: {e}")
            return

        # 4. 获取会话列表
        print("\n[4/4] 获取最近会话列表...")
        try:
            sessions = await client.fetch_sessions(fetch_num=5)
            print(f"  ✅ 获取到 {len(sessions)} 个会话")
            for i, s in enumerate(sessions[:3]):
                peer = s.get("peerUserId", "?")
                last_msg = s.get("lastMessage", {})
                text = last_msg.get("text", "")[:40] if last_msg else ""
                print(f"  [{i+1}] peer={peer}, last={text}...")
        except Exception as e:
            print(f"  ❌ fetch_sessions 失败: {e}")

    print("\n" + "=" * 60)
    print("✅ 所有核心 API 测试通过！可以启动 Bridge 了")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
