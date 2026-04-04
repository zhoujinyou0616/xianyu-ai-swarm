"""
诊断脚本：追踪 Cookie 变化，找出 cookie2 缺失原因
"""
import asyncio
import sys
import os
import json
import hashlib
import time

os.environ["PYTHONIOENCODING"] = "utf-8"
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import aiohttp
from yarl import URL

RAW_COOKIE = "t=f26926ae68a970f3226dde779b57467c; cna=+F5OInMRUk4CAd9oLEAwlcOe; xlly_s=1; tracknick=y%E5%B0%8F%E6%9C%89; unb=734100362; mtop_partitioned_detect=1; havana_lgc_exp=1777277096208; _tb_token_=f9ee33e883ad4; csg=61b41419; sdkSilent=1774771943743; _m_h5_tk=df46eb8a9fa60ff300c572472fc886f7_1774694186102; _m_h5_tk_enc=c546b59e58d0b295ddc81cf7415f97bb"

GOOFISH_ORIGIN = "https://www.goofish.com"
GOOFISH_MTOP_BASE = "https://h5api.m.goofish.com"
MTOP_APP_KEY = "34839810"


def list_cookies(session: aiohttp.ClientSession, label: str):
    """列出所有 cookie"""
    print(f"\n--- Cookies after {label} ---")
    for cookie in session.cookie_jar:
        http_only = "HTTPONLY" if hasattr(cookie, 'http_only') and cookie.get('http_only') else ""
        print(f"  {cookie.key}={cookie.value[:30]}... domain={cookie['domain']} {http_only}")


async def main():
    print("=" * 60)
    print("Cookie Diagnostic Script")
    print("=" * 60)

    # Parse cookies
    cookie_map = {}
    for chunk in RAW_COOKIE.split(";"):
        if "=" not in chunk:
            continue
        key, value = chunk.split("=", 1)
        cookie_map[key.strip()] = value.strip()

    print(f"\nInitial cookie keys: {list(cookie_map.keys())}")
    print(f"Has cookie2: {'cookie2' in cookie_map}")

    jar = aiohttp.CookieJar(unsafe=True)
    jar.update_cookies(cookie_map, response_url=URL(GOOFISH_ORIGIN))
    jar.update_cookies(cookie_map, response_url=URL(GOOFISH_MTOP_BASE))

    async with aiohttp.ClientSession(
        cookie_jar=jar,
        headers={
            "Origin": GOOFISH_ORIGIN,
            "Referer": "https://www.goofish.com/im",
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        timeout=aiohttp.ClientTimeout(total=20),
    ) as session:

        list_cookies(session, "init")

        # Step 1: has_login
        print("\n[1] Calling has_login...")
        url = 'https://passport.goofish.com/newlogin/hasLogin.do'
        data = {
            'appName': 'xianyu',
            'fromSite': '77',
        }
        async with session.post(url, params={'appName': 'xianyu', 'fromSite': '77'}, data=data) as resp:
            result = await resp.json()
            success = result.get('content', {}).get('success', False)
            print(f"  has_login result: {success}")
            # Print Set-Cookie headers
            print(f"  Response headers:")
            for key, val in resp.headers.items():
                if key.lower() in ('set-cookie', 'x-tb-tcd-accesstime'):
                    print(f"    {key}: {val[:100]}")

        list_cookies(session, "has_login")

        # Step 2: Bootstrap token
        print("\n[2] Bootstrap MTOP token (GET request)...")
        api = "mtop.taobao.idlemessage.pc.loginuser.get"
        v = "1.0"
        data_str = "{}"
        url = f"{GOOFISH_MTOP_BASE}/h5/{api}/{v}/"
        params = {
            "jsv": "2.7.2",
            "appKey": MTOP_APP_KEY,
            "api": api,
            "v": v,
            "type": "originaljson",
            "dataType": "json",
            "data": data_str,
        }
        async with session.get(url, params=params) as resp:
            text = await resp.text()
            print(f"  Bootstrap response: {text[:300]}")
            print(f"  Status: {resp.status}")
            for key, val in resp.headers.items():
                if key.lower() == 'set-cookie':
                    print(f"    Set-Cookie: {val[:150]}")

        list_cookies(session, "bootstrap")

        # Step 3: Try MTOP call with sign
        print("\n[3] MTOP API call with sign...")
        # Get token from cookies
        cookies_h5 = session.cookie_jar.filter_cookies(URL(GOOFISH_MTOP_BASE))
        tk_cookie = cookies_h5.get("_m_h5_tk")
        tk = tk_cookie.value.split("_")[0] if tk_cookie else ""
        print(f"  Using token: {tk}")

        t = str(int(time.time() * 1000))
        sign = hashlib.md5(f"{tk}&{t}&{MTOP_APP_KEY}&{data_str}".encode()).hexdigest()
        print(f"  Sign input: {tk}&{t}&{MTOP_APP_KEY}&{data_str}")
        print(f"  Sign: {sign}")

        params = {
            "jsv": "2.7.2",
            "appKey": MTOP_APP_KEY,
            "t": t,
            "sign": sign,
            "api": api,
            "v": v,
            "type": "originaljson",
            "dataType": "json",
            "timeout": "20000",
            "needLogin": "true",
            "sessionOption": "AutoLoginOnly",
            "ecode": "0",
            "data": data_str,
        }
        async with session.post(url, data=params) as resp:
            text = await resp.text()
            print(f"  MTOP response: {text[:500]}")
            for key, val in resp.headers.items():
                if key.lower() == 'set-cookie':
                    print(f"    Set-Cookie: {val[:150]}")

        list_cookies(session, "mtop_call")


if __name__ == "__main__":
    asyncio.run(main())
